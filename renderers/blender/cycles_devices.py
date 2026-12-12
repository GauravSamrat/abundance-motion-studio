"""Inspect and configure Cycles devices inside the selected Blender binary."""
import hashlib
import json
import sys

import bpy
import _cycles

GPU_BACKENDS = ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL")


def capabilities():
    devices, errors = {}, {}
    for backend in ("CPU", *GPU_BACKENDS):
        try:
            devices[backend.lower()] = [device[0] for device in _cycles.available_devices(backend)
                                       if device[1] == backend]
        except (RuntimeError, ValueError, TypeError) as exc:
            errors[backend.lower()] = str(exc)
    return dict(devices=devices, errors=errors,
                openimagedenoise=bool(getattr(_cycles, "with_openimagedenoise", False)),
                blender=bpy.app.version_string)


def select(scene, backend):
    scene.render.engine = "CYCLES"
    if backend == "cpu":
        scene.cycles.device = "CPU"
        return None

    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend.upper()
    devices = list(prefs.get_devices_for_type(backend.upper()))
    device = next((entry for entry in devices if entry.type == backend.upper()), None)
    if device is None:
        raise RuntimeError(f"No selectable Cycles {backend.upper()} device")
    for entry in devices:
        entry.use = entry.id == device.id and entry.type == device.type
    scene.cycles.device = "GPU"
    return dict(name=device.name, fingerprint=hashlib.sha256(device.id.encode()).hexdigest())


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    if not args:
        result = capabilities()
    else:
        backend, = args
        scene = bpy.context.scene
        device = select(scene, backend)
        scene.render.resolution_x = scene.render.resolution_y = 8
        scene.render.resolution_percentage = 100
        scene.cycles.samples = 1
        scene.cycles.use_denoising = False
        # A device can enumerate successfully while its kernel fails to initialize.
        if bpy.ops.render.render() != {"FINISHED"}:
            raise RuntimeError(f"Cycles {backend.upper()} smoke render did not finish")
        result = dict(backend=backend, device=device)
    print("AMS_DEVICE", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
