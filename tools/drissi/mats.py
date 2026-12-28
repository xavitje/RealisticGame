"""Blender materials per slot name. Per car: colours in SPEC['kleur']."""
import bpy
import bl


def make(paint=(.4, .01, .012), flake=.35, rough=.28, leer=(.25, .012, .012), leer2=(.02, .02, .022), dash=(.02, .02, .022), naad=(.5, .05, .04), accent=(.9, .2, .02),
         velg=(.035, .036, .04), klauw=(.5, .02, .02), koplamp=(1, 1, 1), achter=(1, .03, .02), scherm=(.15, .6, .9), stof=(.2, .19, .17), carbon_paint=False, cabine=None, lijn=None, sfeer=None, lak=1., grijs=(.15, .155, .16)):
    p = bl.principled
    M = dict(
        paint=p("paint", paint, rough, flake, lak), paint2=p("paint2", cabine or (.012, .012, .014), .12, .0, 1), rubber=p("rubber", (.012, .012, .013), .75), velg=p("velg", velg, .28, .85, .4),
        grijs=p("grijs", grijs, .5, .35), metaal2=p("metaal2", tuple(c * 2.2 for c in grijs), .38, .7), klauw=p("klauw", klauw, .35, 0, .8), remschijf=p("remschijf", (.32, .31, .30), .35, 1), chroom=p("chroom", (.8, .8, .8), .12, 1), metaal=p("metaal", (.48, .48, .49), .28, 1),
        uitlaat=p("uitlaat", (.35, .33, .31), .25, 1), zwart=p("zwart", (.008, .008, .009), .5), carbon=p("carbon", (.018, .018, .02), .3, .0, 1), rooster=p("rooster", (.012, .012, .013), .45, .3),
        accent=p("accent", accent, .3, .2, .8), lijn=p("lijn", lijn or accent, .3, .4, .6), spiegel=p("spiegel", (.8, .82, .85), .02, 1),
        lamp_voor=p("lamp_voor", (.9, .9, .9), .2, emit=koplamp, power=14), lamp_achter=p("lamp_achter", (.5, .01, .01), .2, emit=achter, power=7), lamp_huis=p("lamp_huis", (.02, .02, .024), .15, .5, 1),
        knipper=p("knipper", (.9, .3, .02), .25),
        leer=p("leer", leer, .48), leer2=p("leer2", leer2, .5), dash=p("dash", dash, .6), naad=p("naad", naad, .6), stof=p("stof", stof, .9), tapijt=p("tapijt", (.012, .012, .013), .95), hemel=p("hemel", (.03, .03, .032), .9),
        riem=p("riem", (.55, .01, .01), .6), wijzerplaat=p("wijzerplaat", (.01, .01, .012), .4), wijzer=p("wijzer", (.8, .8, .8), .4, emit=(1, 1, 1), power=.8), naald=p("naald", (.9, .1, .02), .4, emit=(1, .12, .02), power=1.5),
        schermglas=p("schermglas", (.006, .008, .012), .06, 0, 1), sfeer=p("sfeer", sfeer or accent, .4, emit=sfeer or accent, power=3),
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
    return M
