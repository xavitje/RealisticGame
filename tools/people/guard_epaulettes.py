"""Museumkraak: put the shoulder boards (make_epaulettes.py) on the guard: one per side, lying on the shoulder from the
collar to the shoulder seam, attached to the clavicle bone so they follow every animation.
Placement from the bones (MetaHumans differ in size): start 12 % along clavicle -> upperarm, LIFT0 cm up; end 98 %,
LIFT1 cm up (the shoulder top sits higher above the bones near the arm). Env GUARD_EP_LIFT="7.0,10.0" to tune.
For the game the same placement belongs in the guard's character setup (spawn + attach at BeginPlay).
"""
import os

import unreal

V = unreal.Vector
LIFT0, LIFT1 = (float(v) for v in os.environ.get("GUARD_EP_LIFT", "7.0,10.0").split(","))  # 4/7 sank into the shirt
MESHES = ["/Game/Outfits/Guard/SM_Epaulette", "/Game/Outfits/Guard/SM_EpauletteTrim"]
LENGTH = 13.0


def lerp(a, b, t):
    return a + (b - a) * t


def attach(body):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    W = unreal.RelativeTransformSpace.RTS_WORLD
    keep = unreal.AttachmentRule.KEEP_WORLD
    out = []
    for side in "lr":
        clav = body.get_socket_transform(f"clavicle_{side}", W).translation
        arm = body.get_socket_transform(f"upperarm_{side}", W).translation
        a = lerp(clav, arm, 0.12) + V(0, 0, LIFT0)
        b = lerp(clav, arm, 0.98) + V(0, 0, LIFT1)
        rot = unreal.MathLibrary.make_rot_from_xz(b - a, V(0, 0, 1))
        scale = V((b - a).length() / LENGTH, 1, 1)
        for path in MESHES:
            e = eas.spawn_actor_from_class(unreal.StaticMeshActor, lerp(a, b, 0.5), rot)
            e.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            e.static_mesh_component.set_static_mesh(unreal.load_asset(path))
            e.set_actor_scale3d(scale)
            e.attach_to_component(body, f"clavicle_{side}", keep, keep, keep, False)
            out.append(e)
        unreal.log(f"[guard] epaulette {side}: {(b - a).length():.1f} cm long, lift {LIFT0}/{LIFT1}, clav {clav} arm {arm} "
                   f"-> {out[-1].get_actor_location()} parent {out[-1].get_attach_parent_actor()}")
    return out
