"""M_Interior (Rafi 10-12, the Spider-Man trick): house windows show a fake room behind the glass, no 3D interior.

Every house window pane (gevel.window_uv) carries one 0-1 UV over the whole opening; the U integer is the room
(0..15, a cell of the 4 x 4 room atlas), the V integer the height/width ratio in quarters. Per pixel the view ray is
traced through a box room (W x H x D, the rooms of tools/room/interior_v2.py) and the hit point is projected the way
the Blender camera saw that room (camera C in front of the window, framing W x H), so walls, floor and furniture shift
with parallax. The window is a ~1.1 m hole in the room front (its own ratio), so the room keeps its real size. Some rooms get a curtain or blind layer
(gordijnen.png, curtain_atlas.py) flat on the glass. The atlas has a day and a night version; Nacht (0-1) blends them
(the night renders already have ~30 % of the rooms dark). On top: an opaque, slightly rough glass, so Lumen reflects the street.

Run (headless):  python tools/unreal/run_ue.py interior_master "M_Interior" "kamers achter de ramen" --cmd D:/RG_y/tools/unreal/interior_master.py
As a library (LAB_NO_AUTORUN): build(night=1.0, save=False) switches the editor to night for shots.
"""
import os
import pathlib
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
_auto = os.environ.get("LAB_NO_AUTORUN")
os.environ["LAB_NO_AUTORUN"] = "1"
import build_level as bl  # noqa: E402

IMG = ROOT / "renders" / "stad" / "audit2" / "interieur"
DAY_GAIN, NIGHT_GAIN = 600.0, 3.0      # emissive scale: the Wereld's day exposure is EV100 13-15.5

# Rt = the view ray in tangent space (x along +U = right, y along +V = down the image, z = out of the glass)
HLSL = r"""
const float W = 3.4, H = 2.6, D = 4.5, CC = 4.5;
float room = floor(UV.x);
float fu = frac(UV.x);
float vb = 1.0 - UV.y;                // the FBX import flips V; vb is Blender's V (aspect + 0-1 from the bottom)
float asp = max(floor(vb), 1.0) * 0.25;
float fv = 1.0 - frac(vb);            // 0 at the top of the opening, like the image rows
// the window is a real-size hole (sill 0.75 m) in the front of a real-size room, not the whole room shrunk into the
// window: from the street you then look deep in (and up at the ceiling from below, as in life)
float cw, ch;
// stap 20: UV 1 holds the opening's real size in metres (gevel.pane, V flipped by the import like UV 0); a tile built
// before that has no UV 1 and Unreal hands UV 0 again: then the old guess, a ~1.1 m wide hole of the quantised ratio
bool sized = abs(Size.x - UV.x) + abs(Size.y - UV.y) > 1e-3 && Size.x > 0.05;   // (or zeros)
if (sized) { cw = max(Size.x, 0.2); ch = max(1.0 - Size.y, 0.2); }
else { ch = min(1.1 * asp, H - 0.6); cw = ch / asp; }
// wide panes (shop and office fronts, Rafi: "a giant kitchen"): an office or an empty room, not a home
if (cw > 1.9) { float q = frac(room * 0.618034); room = q < 0.4 ? 11.0 : (q < 0.8 ? 12.0 : 15.0); }
// the room keeps its height and depth in metres; only a pane wider or taller than the room widens it
// shortcut: a pane over ~2.8 m stretches the room picture sideways; tile or widen the room renders if that shows
float Wr = max(W, cw + 0.6), Hr = max(H, ch + 0.2);
float X = (Wr - cw) * 0.5 + fu * cw;
float Y = max(Hr - 0.75 - ch, 0.1) + fv * ch;
float3 r = float3(Rt.x, Rt.y, max(-Rt.z, 1e-3));
float tx = r.x > 0 ? (Wr - X) / r.x : (r.x < 0 ? -X / r.x : 1e9);
float ty = r.y > 0 ? (Hr - Y) / r.y : (r.y < 0 ? -Y / r.y : 1e9);
float t = min(min(tx, ty), D / r.z);
float hx = X + r.x * t, hy = Y + r.y * t, hd = r.z * t;
float s = CC / (CC + hd);
float2 iuv = clamp(float2(0.5 + (hx / Wr - 0.5) * s, 0.5 + (hy / Hr - 0.5) * s), 0.004, 0.996);
float2 cell = float2(fmod(room, 4.0), floor(room / 4.0));
float2 auv = (cell + iuv) * 0.25;
// shortcut: mip from the distance only (no screen derivatives in Nanite compute shading), tuned on ~1 m windows
// at 10 m in a 1920 px shot (~1 atlas texel per pixel); grazing views alias a little
float mip = clamp(log2(Dist * 0.001), 0.0, 8.0);
float3 day = Day.SampleLevel(DaySampler, auv, mip).rgb;
float3 night = Night.SampleLevel(NightSampler, auv, mip).rgb;
float3 col = lerp(day * DayGain, night * NightGain, Nacht);
// a curtain or blind on about a third of the windows, chosen by room and ratio
float h = frac(sin(room * 12.9898 + floor(vb) * 78.233) * 43758.5453);
if (h < 0.35) {
    float k = 1.0 + floor(frac(h * 31.7) * 7.0);
    float2 cuv = (float2(fmod(k, 4.0), floor(k / 4.0)) + clamp(float2(fu, fv), 0.004, 0.996)) / float2(4.0, 2.0);
    float4 c = Cur.SampleLevel(CurSampler, cuv, max(mip - 1.0, 0.0));
    float3 avg = Night.SampleLevel(NightSampler, (cell + 0.5) * 0.25, 10.0).rgb;   // the room's own light at night
    float3 lit = lerp(c.rgb * DayGain * 0.35, c.rgb * avg * NightGain * 2.5, Nacht);
    col = lerp(col, lit, c.a);
}
return col;
"""


def tijd(night=0.0):
    """MPC_Tijd with the scalar Nacht (0 day, 1 night), created once and saved."""
    path = f"{bl.G}/Materials/MPC_Tijd"
    mpc = unreal.load_asset(path)
    if not mpc:
        mpc = bl.at.create_asset("MPC_Tijd", f"{bl.G}/Materials", unreal.MaterialParameterCollection,
                                 unreal.MaterialParameterCollectionFactoryNew())
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", "Nacht")
        p.set_editor_property("default_value", night)
        mpc.set_editor_property("scalar_parameters", [p])
        bl.eal.save_loaded_asset(mpc)
    return mpc


def build(night=0.0, save=True):
    path = f"{bl.G}/Materials/M_Interior"
    m = unreal.load_asset(path)
    if m:       # edit in place: every tile's window slot keeps pointing at it
        bl.mel.delete_all_material_expressions(m)
    else:
        m = bl.at.create_asset("M_Interior", f"{bl.G}/Materials", unreal.Material, unreal.MaterialFactoryNew())
    tex = dict(Day=bl.texture(IMG / "v2" / "atlas_v4c_dag.jpg"), Night=bl.texture(IMG / "v2" / "atlas_v4c_nacht.jpg"),
               Cur=bl.texture(IMG / "gordijnen.png"))
    for t in tex.values():      # sampled in a Custom node: the streamer sees no UV use and keeps only blurry low mips
        t.set_editor_property("never_stream", True)
        bl.eal.save_loaded_asset(t)
    c = bl.custom(m, -300, 0, HLSL, ["UV", "Size", "Rt", "Dist", "Day", "Night", "Cur", "Nacht", "DayGain", "NightGain"])
    uv = bl.expr(m, unreal.MaterialExpressionTextureCoordinate, -900, -300)
    size = bl.expr(m, unreal.MaterialExpressionTextureCoordinate, -900, -360, coordinate_index=1)
    cam = bl.expr(m, unreal.MaterialExpressionCameraVectorWS, -1100, -200)
    rt = bl.expr(m, unreal.MaterialExpressionTransform, -900, -200,
                 transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                 transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    neg = bl.expr(m, unreal.MaterialExpressionMultiply, -1000, -200, const_b=-1.0)     # CameraVector points to the eye
    bl.mel.connect_material_expressions(cam, "", neg, "A")
    bl.mel.connect_material_expressions(neg, "", rt, "")
    dist = bl.expr(m, unreal.MaterialExpressionPixelDepth, -900, -100)
    links = dict(UV=uv, Size=size, Rt=rt, Dist=dist)
    y = 0
    for k, t in tex.items():
        links[k] = bl.expr(m, unreal.MaterialExpressionTextureObject, -900, y, texture=t)
        y += 120
    # day/night lives in MPC_Tijd: the game (and nacht_setup.py) flips it at runtime without recompiling any shader
    links["Nacht"] = bl.expr(m, unreal.MaterialExpressionCollectionParameter, -900, y, collection=tijd(night),
                             parameter_name="Nacht")
    y += 80
    for k, v in (("DayGain", DAY_GAIN), ("NightGain", NIGHT_GAIN)):
        links[k] = bl.expr(m, unreal.MaterialExpressionScalarParameter, -900, y, parameter_name=k, default_value=v)
        y += 80
    for k, e in links.items():
        bl.mel.connect_material_expressions(e, "", c, k)
    bl.mel.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    base = bl.expr(m, unreal.MaterialExpressionConstant3Vector, -300, -300, constant=unreal.LinearColor(0.02, 0.021, 0.022, 1))
    rough = bl.expr(m, unreal.MaterialExpressionConstant, -300, -200, r=0.1)      # a little dirt on the glass
    bl.mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    bl.mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    bl.mel.recompile_material(m)
    if save:
        bl.eal.save_loaded_asset(m)
    unreal.log_warning(f"[interior] M_Interior built (Nacht {night}, saved {save})")
    return m


if not _auto:
    build()
