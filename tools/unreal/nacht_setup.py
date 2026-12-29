"""Night for test shots (LAB_SETUP_PY of shoot_wereld.py, nothing saved): run set_tijd.py with LAB_TIJD=1 first for M_Interior's night atlas; the sun down to
moonlight, a dim sky and the exposure opened to a night street (fixed at EV100 2: auto exposure would brighten the street until the lit windows clip). Street lights and shop glow: straatlicht.py (runs this first)."""
import unreal

for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        a.light_component.set_intensity(0.08)
        a.light_component.set_light_color(unreal.LinearColor(0.6, 0.7, 1.0, 1))
    elif isinstance(a, unreal.SkyLight):
        a.light_component.set_intensity(0.05)
    elif isinstance(a, unreal.PostProcessVolume) and a.unbound:
        s = a.settings
        for k in ("auto_exposure_min_brightness", "auto_exposure_max_brightness"):
            s.set_editor_property("override_" + k, True)     # without its override flag a value is ignored
            s.set_editor_property(k, 2 ** 2.0 / 8)
        a.set_editor_property("settings", s)
    if "Nachtlicht" in [str(t) for t in a.tags]:              # saved street/shop lights (wereld_straatlicht.py), off by day
        for c in a.get_components_by_class(unreal.PointLightComponent):
            c.set_visibility(True)
unreal.log_warning("[nacht] night set (not saved)")
