"""Blender materials per slot name. Per car: colours in SPEC['kleur']."""
import os
import bpy
import bl
import ui

HERE = os.path.dirname(os.path.abspath(__file__))
# slot -> (map, metres per tile, colour detail, roughness variation, bump in mm). The scans are box projected in metres: no UVs needed.
TEX = dict(leer=("leer", .22, .6, .5, .35), leer2=("leer", .22, .6, .5, .35), dash=("leer_grof", .30, .5, .8, .45), carbon=("carbon", .045, 1.6, .6, .10), geborsteld=("geborsteld", .12, .45, 1.0, .006), metaal=("geborsteld", .12, .35, .9, .006),
           metaal2=("plastic", .5, 1, 1.5, .02), rubber=("rubber", .30, .8, 1, .4), zwart=("leer_grof", .12, .4, .8, .15), tapijt=("tapijt", .25, 1.6, 1, 2.2), stof=("stof", .12, 1.2, 1, .5), hemel=("alcantara", .15, 1.5, 1, .35), alcantara=("alcantara", .10, 2.0, 1, .5),
           grijs=("plastic", .4, 1, 1.5, .10), velg=("plastic", .5, 1, 1.6, .02), remschijf=("geborsteld", .15, 1.5, 1.5, .03), luidspreker=("mesh", .03, 2.0, 1, .4), riem=("stof", .04, 1, 1, .5), rooster=("plastic", .4, 1, 1.5, .05))


def texture(m, key):
    """Lay a scan over the plain material: colour detail, roughness variation and fine relief."""
    f, size, cd, rv, bump = TEX[key]
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    co, mp, im, sp = N("ShaderNodeTexCoord"), N("ShaderNodeMapping"), N("ShaderNodeTexImage"), N("ShaderNodeSeparateColor")
    im.image = bpy.data.images.load(f"{HERE}/tex/{f}.png", check_existing=True)
    im.image.colorspace_settings.name = "Non-Color"
    im.projection, im.projection_blend = "BOX", .25
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    L(co.outputs["Object"], mp.inputs[0]); L(mp.outputs[0], im.inputs[0]); L(im.outputs[0], sp.inputs[0])

    def around(out, base, amount):                                   # base * or + (value - .5) * amount
        a = N("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; a.use_clamp = False
        a.inputs[1].default_value, a.inputs[2].default_value = amount, base - .5 * amount
        L(out, a.inputs[0])
        return a.outputs[0]
    mul = N("ShaderNodeVectorMath"); mul.operation = "SCALE"
    mul.inputs[0].default_value = b.inputs["Base Color"].default_value[:3]
    L(around(sp.outputs[0], 1, 2 * cd), mul.inputs["Scale"])
    L(mul.outputs[0], b.inputs["Base Color"])
    r = b.inputs["Roughness"].default_value
    c = N("ShaderNodeClamp"); c.inputs["Min"].default_value, c.inputs["Max"].default_value = .06, .98
    L(around(sp.outputs[1], r, rv), c.inputs[0]); L(c.outputs[0], b.inputs["Roughness"])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 1, bump * .001
    L(sp.outputs[2], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"])
    return m


def lacquer(m, rough, coat, dust=.55):
    """Real car paint: metal flakes, a clear coat with orange peel, and a thin film of road dust that gets thicker near the ground."""
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    col = b.inputs["Base Color"].default_value[:3]
    co = N("ShaderNodeTexCoord")

    def noise(scale, detail=2):
        n = N("ShaderNodeTexNoise"); n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        L(co.outputs["Object"], n.inputs["Vector"])
        return n.outputs[0]

    def math_(op, a, b_, clamp=False):
        x = N("ShaderNodeMath"); x.operation, x.use_clamp = op, clamp
        for i, v in enumerate((a, b_)):
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: L(v, x.inputs[i])
        return x.outputs[0]
    fl = math_("MULTIPLY_ADD", noise(1800, 0), .9); fl.node.inputs[2].default_value = .55      # flakes: tiny brighter and darker grains
    z = N("ShaderNodeSeparateXYZ"); L(co.outputs["Object"], z.inputs[0])
    low = math_("SUBTRACT", 1, math_("DIVIDE", z.outputs[2], .75), True)                        # 1 at the road, 0 above 75 cm
    d = math_("MULTIPLY", math_("ADD", math_("MULTIPLY", math_("POWER", low, 2), .55), .05), math_("MULTIPLY", noise(5, 6), 1.5), True)
    d = math_("MULTIPLY", d, dust, True)
    sc = N("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs[0].default_value = col; L(fl, sc.inputs["Scale"])
    mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; L(d, mx.inputs["Factor"]); L(sc.outputs[0], mx.inputs["A"]); mx.inputs["B"].default_value = (.17, .145, .115, 1)
    L(mx.outputs["Result"], b.inputs["Base Color"])
    L(math_("ADD", math_("MULTIPLY", d, .8), rough, True), b.inputs["Roughness"])
    L(math_("MULTIPLY", math_("SUBTRACT", 1, math_("MULTIPLY", d, 1.6), True), coat), b.inputs["Coat Weight"])
    L(math_("ADD", math_("MULTIPLY", noise(9, 5), .10), math_("MULTIPLY", d, .7)), b.inputs["Coat Roughness"])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 1, .00006
    L(noise(160, 1), bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Coat Normal"])
    return m


def picture(name, img, rough=.18, power=0.):
    """Slot ui_*: an image on a quad (gauge face, screen, key caps, plate); transparent where the image is."""
    m = bl.principled(name, (0, 0, 0), rough)
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    im = N("ShaderNodeTexImage"); im.image = bpy.data.images.load(img, check_existing=False)
    L(im.outputs[0], b.inputs["Base Color"]); L(im.outputs[1], b.inputs["Alpha"])
    if power:
        L(im.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = power
    return m


def make(paint=(.4, .01, .012), flake=.35, rough=.38, leer=(.25, .012, .012), leer2=(.02, .02, .022), dash=(.02, .02, .022), naad=(.5, .05, .04), accent=(.9, .2, .02),
         velg=(.035, .036, .04), klauw=(.5, .02, .02), koplamp=(1, 1, 1), achter=(1, .03, .02), scherm=(.15, .6, .9), alc=None, kenteken='DW-800-X', stof=(.2, .19, .17), carbon_paint=False, cabine=None, lijn=None, sfeer=None, lak=1., stof_op_lak=.55, grijs=(.15, .155, .16)):
    p = bl.principled
    M = dict(
        paint=p("paint", paint, rough, flake, lak), paint2=p("paint2", cabine or (.012, .012, .014), .12, .0, 1), rubber=p("rubber", (.022, .022, .022), .85), velg=p("velg", tuple(min(1, c * 1.8 + .02) for c in velg), .40, .85, .2),
        grijs=p("grijs", grijs, .5, .35), metaal2=p("metaal2", tuple(c * 2.2 for c in grijs), .38, .7), klauw=p("klauw", klauw, .35, 0, .8), remschijf=p("remschijf", (.32, .31, .30), .35, 1), chroom=p("chroom", (.62, .62, .62), .16, 1), metaal=p("metaal", (.42, .42, .43), .36, 1),
        uitlaat=p("uitlaat", (.35, .33, .31), .25, 1), zwart=p("zwart", (.012, .012, .013), .58), carbon=p("carbon", (.022, .022, .024), .38, .0, .7), rooster=p("rooster", (.012, .012, .013), .45, .3),
        accent=p("accent", accent, .3, .2, .8), lijn=p("lijn", lijn or accent, .3, .4, .6), spiegel=p("spiegel", (.8, .82, .85), .02, 1),
        lamp_voor=p("lamp_voor", (.9, .9, .9), .2, emit=koplamp, power=5), lamp_achter=p("lamp_achter", (.5, .01, .01), .2, emit=achter, power=7), lamp_huis=p("lamp_huis", (.02, .02, .024), .15, .5, 1),
        koplens=p("koplens", (.75, .8, .88), .04, .75, 1), knipper=p("knipper", (.9, .3, .02), .25),
        leer=p("leer", leer, .55), leer2=p("leer2", leer2, .58), dash=p("dash", dash, .68), alcantara=p("alcantara", alc or tuple(.5 * c + .008 for c in leer2), .95), geborsteld=p("geborsteld", (.42, .42, .43), .34, 1), luidspreker=p("luidspreker", (.03, .03, .032), .5, .6), glans=p("glans", (.006, .006, .007), .12, 0, .6), naad=p("naad", naad, .6), stof=p("stof", stof, .9), tapijt=p("tapijt", (.028, .028, .030), .95), hemel=p("hemel", (.03, .03, .032), .9),
        riem=p("riem", (.55, .01, .01), .6), wijzerplaat=p("wijzerplaat", (.01, .01, .012), .4), wijzer=p("wijzer", (.8, .8, .8), .4, emit=(1, 1, 1), power=.8), naald=p("naald", (.9, .1, .02), .4, emit=(1, .12, .02), power=1.5),
        schermglas=p("schermglas", (.006, .008, .012), .06, 0, 1), sfeer=p("sfeer", sfeer or accent, .4, emit=sfeer or accent, power=.9),
    )
    for n, c in dict(wit=(.8, .9, 1), rood=(1, .06, .04), groen=(.1, .8, .3), blauw=(.1, .35, 1), accent=accent).items():
        M["scherm_" + n] = p("scherm_" + n, c, .4, emit=c, power=1.6)
    M["scherm"] = p("scherm", scherm, .4, emit=scherm, power=1.8)
    for n, t in (("glas", .80), ("glas_donker", .30)):            # thin tinted glass: see-through + clear reflection
        m = p(n, (.02, .02, .02), .03)
        nt = m.node_tree
        b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        out = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL")
        for x in list(nt.nodes):
            if x not in (b, out):
                nt.nodes.remove(x)
        N = nt.nodes.new
        tr, gl, mx, lw, pw, ad = N("ShaderNodeBsdfTransparent"), N("ShaderNodeBsdfGlossy"), N("ShaderNodeMixShader"), N("ShaderNodeLayerWeight"), N("ShaderNodeMath"), N("ShaderNodeMath")
        tr.inputs[0].default_value = (t, t * 1.01, t, 1)
        gl.inputs["Roughness"].default_value = .02
        lw.inputs[0].default_value = .5                          # facing: the same from both sides, unlike the Fresnel node
        pw.operation, pw.inputs[1].default_value = "POWER", 4
        ad.operation, ad.inputs[1].default_value, ad.use_clamp = "ADD", .05, True
        for x, y in ((lw.outputs["Facing"], pw.inputs[0]), (pw.outputs[0], ad.inputs[0]), (ad.outputs[0], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]), (gl.outputs[0], mx.inputs[2]), (mx.outputs[0], out.inputs[0])):
            nt.links.new(x, y)
        M[n] = m
    for k in TEX:
        texture(M[k], k)
    lacquer(M["paint"], rough, lak, stof_op_lak)
    lacquer(M["paint2"], .35, .8, stof_op_lak)
    for n, (img, rgh, pw) in ui.images(scherm, accent, kenteken).items():
        M["ui_" + n] = picture("ui_" + n, img, rgh, pw)
    return M
