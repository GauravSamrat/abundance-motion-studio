"""Resolve a bounded Cycles device before a render plan is keyed."""
import json
from pathlib import Path
import platform
import subprocess

PROBE = Path(__file__).resolve().parents[1] / "renderers/blender/cycles_devices.py"
GPU_BACKENDS = ("optix", "cuda")
DEVICE_CHOICES = ("cpu", "cuda", "optix", "gpu", "auto")


class DeviceUnavailable(RuntimeError):
    pass


def probe(backend=None):
    command = ["blender", "-b", "--factory-startup", "--disable-autoexec", "-noaudio", "-t", "1",
               "--python-exit-code", "1", "-P", str(PROBE), "--"]
    if backend:
        command.append(backend)
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=45 if backend else 15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DeviceUnavailable(f"Blender capability probe failed: {exc}") from exc
    for line in reversed(result.stdout.splitlines()):
        if result.returncode == 0 and line.startswith("AMS_DEVICE "):
            return json.loads(line.removeprefix("AMS_DEVICE "))
    details = (result.stderr + "\n" + result.stdout).strip()
    raise DeviceUnavailable(f"Blender {backend or 'device'} probe failed:\n{details[-1400:]}")


def nvidia_driver():
    try:
        result = subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                                capture_output=True, text=True, check=True, timeout=5)
        return sorted(set(result.stdout.splitlines()))
    except (OSError, subprocess.SubprocessError):
        return []


def resolve(requested, allow_cpu=False):
    """Return effective backend and provenance. Never relabel a GPU failure as a GPU result."""
    if requested not in DEVICE_CHOICES:
        raise ValueError(f"Unknown render device {requested}")
    errors = []
    if requested != "cpu":
        try:
            capabilities = probe()
        except DeviceUnavailable as exc:
            errors.append(str(exc))
        else:
            candidates = GPU_BACKENDS if requested in ("auto", "gpu") else (requested,)
            for backend in candidates:
                if not capabilities["devices"].get(backend):
                    detail = capabilities["errors"].get(backend, "no device reported by Cycles")
                    errors.append(f"{backend.upper()}: {detail}")
                    continue
                try:
                    checked = probe(backend)
                except DeviceUnavailable as exc:
                    errors.append(str(exc))
                    continue
                identity = checked["device"]
                if backend in ("cuda", "optix"):
                    identity = dict(identity, driver=nvidia_driver())
                return dict(requested=requested, backend=backend, identity=identity, fallback=None)
        if requested != "auto" and not allow_cpu:
            raise DeviceUnavailable(f"No usable Cycles device for {requested}: " + "\n".join(errors))
    return dict(requested=requested, backend="cpu",
                identity={"architecture": platform.machine()},
                fallback="\n".join(errors) if errors else None)
