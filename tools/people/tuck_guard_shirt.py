"""Museumkraak: stop the guard's cargo pants poking through his shirt at the belly (navy blotches in the renders).

Run: UnrealEditor-Cmd <MensenLab.uproject> -run=pythonscript -script=tools/people/tuck_guard_shirt.py
Both Fab items are fitted to the body separately, so around the waist the pants surface ends up outside the shirt.
Fix in the shirt's own material (only the guard wears Shirt_04): World Position Offset pushes the shirt outward along
its normal in a band around the waist of the torso, measured on the unskinned mesh (PreSkinnedPosition, cm, z up from
the feet): height WAIST_LO..WAIST_HI, and only within TORSO_R of the vertical axis so the cuffs (hands hang at that
height) stay put. Amount = scalar parameter TuckPush (cm) on MI_Shirt_04. Running it again replaces nothing twice:
it stops if the material already has the TuckPush parameter.
"""
import unreal

M = "/Game/Outfits/Shirt_04/Shirt_04/Materials/M_Shirt_04"
MI = "/Game/Outfits/Shirt_04/Shirt_04/Materials/MI_Shirt_04"
WAIST_LO, WAIST_HI = (78.0, 86.0), (108.0, 116.0)   # ramp in, ramp out (cm)
TORSO_R = (21.0, 27.0)                              # full push inside 21 cm, none beyond 27 cm
PUSH_CM = 3.0

mel = unreal.MaterialEditingLibrary


def tuck(mat):
    """Give a shirt's master material the push (dress_shop.py uses it on its own copies of other shirts)."""
    if "TuckPush" in [str(n) for n in mel.get_scalar_parameter_names(mat)]:
        unreal.log("GUARDTUCK already there, only setting the amount")
        return
    X = [-1400]

    def node(cls, **props):
        X[0] += 200
        e = mel.create_material_expression(mat, cls, X[0], 1400)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(a, b, pin=""):
        assert mel.connect_material_expressions(a, "", b, pin), (a, b, pin)

    def smooth(lo, hi, value):
        s = node(unreal.MaterialExpressionSmoothStep, const_min=lo, const_max=hi)
        link(value, s, "Value")
        return s

    pre = node(unreal.MaterialExpressionPreSkinnedPosition)
    z = node(unreal.MaterialExpressionComponentMask, r=False, g=False, b=True, a=False)
    xy = node(unreal.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False)
    link(pre, z)
    link(pre, xy)
    dot = node(unreal.MaterialExpressionDotProduct)
    link(xy, dot, "A")
    link(xy, dot, "B")
    r = node(unreal.MaterialExpressionSquareRoot)
    link(dot, r)
    up, down, inside = smooth(*WAIST_LO, z), smooth(*WAIST_HI, z), smooth(*TORSO_R, r)
    band = node(unreal.MaterialExpressionSubtract)          # up - down: 1 inside the band
    link(up, band, "A")
    link(down, band, "B")
    torso = node(unreal.MaterialExpressionOneMinus)
    link(inside, torso)
    mask = node(unreal.MaterialExpressionMultiply)
    link(band, mask, "A")
    link(torso, mask, "B")
    amount = node(unreal.MaterialExpressionScalarParameter, parameter_name="TuckPush", default_value=PUSH_CM)
    scaled = node(unreal.MaterialExpressionMultiply)
    link(mask, scaled, "A")
    link(amount, scaled, "B")
    nrm = node(unreal.MaterialExpressionVertexNormalWS)
    push = node(unreal.MaterialExpressionMultiply)
    link(nrm, push, "A")
    link(scaled, push, "B")
    old = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    if old:  # keep whatever offset the shirt already had
        total = node(unreal.MaterialExpressionAdd)
        link(old, total, "A")
        link(push, total, "B")
        push = total
    assert mel.connect_material_property(push, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"GUARDTUCK added (had offset before: {bool(old)})")


if __name__ == "__main__":
    tuck(unreal.load_asset(M))
    mi = unreal.load_asset(MI)
    mel.set_material_instance_scalar_parameter_value(mi, "TuckPush", PUSH_CM)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    unreal.log(f"GUARDTUCK TuckPush = {PUSH_CM} cm")
