"""GPU for Cycles in a --factory-startup process. Device preferences are NOT saved in a .blend, so every script
that opens a saved scene and renders must call use_gpu() first, or Cycles silently renders on the CPU."""
import bpy


def use_gpu(scene, tag="render"):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device = "CPU"
    for backend in ("OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.refresh_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == backend
            device = backend
            break
    scene.cycles.device = "GPU" if device != "CPU" else "CPU"
    print(f"[{tag}] Cycles device: {device}", flush=True)
    return device
