import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cache import SceneCache
from plate_adapter import Plates
from render_device import DeviceUnavailable, resolve
from timeline import segment_fingerprint


class DeviceTests(unittest.TestCase):
    @patch("render_device.probe")
    def test_cpu_skips_accelerator_probes(self, probe):
        self.assertEqual(resolve("cpu")["backend"], "cpu")
        probe.assert_not_called()

    @patch("render_device.probe", return_value={"devices": {"hip": ["Example"]}, "errors": {}})
    def test_explicit_unavailable_and_opt_in_fallback(self, probe):
        with self.assertRaisesRegex(DeviceUnavailable, "CUDA"):
            resolve("cuda")
        fallback = resolve("cuda", allow_cpu=True)
        self.assertEqual((fallback["requested"], fallback["backend"]), ("cuda", "cpu"))
        self.assertIn("no device reported", fallback["fallback"])
        self.assertEqual(resolve("auto")["backend"], "cpu")

    @patch("render_device.nvidia_driver", return_value=["550.90.07"])
    @patch("render_device.probe")
    def test_auto_tries_cuda_when_optix_smoke_render_fails(self, probe, driver):
        probe.side_effect = [
            {"devices": {"optix": ["Example"], "cuda": ["Example"]}, "errors": {}},
            DeviceUnavailable("OptiX initialization failed"),
            {"backend": "cuda", "device": {"name": "Example", "fingerprint": "example"}},
        ]
        selected = resolve("auto")
        self.assertEqual(selected["backend"], "cuda")
        self.assertEqual(selected["identity"]["driver"], ["550.90.07"])
        self.assertEqual([call.args for call in probe.call_args_list], [(), ("optix",), ("cuda",)])

    @patch("render_device.probe")
    def test_auto_falls_back_to_cpu_when_both_smoke_renders_fail(self, probe):
        probe.side_effect = [
            {"devices": {"optix": ["Example"], "cuda": ["Example"], "hip": ["Example"]}, "errors": {}},
            DeviceUnavailable("OptiX initialization failed"),
            DeviceUnavailable("CUDA initialization failed"),
        ]
        selected = resolve("auto")
        self.assertEqual(selected["backend"], "cpu")
        self.assertIn("OptiX initialization failed", selected["fallback"])
        self.assertIn("CUDA initialization failed", selected["fallback"])
        self.assertEqual([call.args for call in probe.call_args_list], [(), ("optix",), ("cuda",)])

    @patch("plate_adapter.subprocess.check_output", return_value="Blender fixture")
    @patch("creative.checked_source", return_value=Path("fixture.blend"))
    @patch("render_device.nvidia_driver", return_value=[])
    @patch("render_device.probe")
    def test_default_plate_device_prefers_optix(self, probe, driver, source, version):
        probe.side_effect = [
            {"devices": {"optix": ["Example"], "cuda": ["Example"]}, "errors": {}},
            {"backend": "optix", "device": {"name": "Example", "fingerprint": "example"}},
        ]
        project = json.loads((ROOT / "projects/encounter.json").read_text())
        project["creative"].pop("quality", None)
        with tempfile.TemporaryDirectory() as folder:
            plates = Plates(project, "balanced", folder)
        device = plates.report["device"]
        self.assertEqual((device["requested"], device["backend"], device["fallback"]),
                         ("auto", "optix", None))
        self.assertEqual([call.args for call in probe.call_args_list], [(), ("optix",)])

    @patch("plate_adapter.subprocess.check_output", return_value="Blender fixture")
    @patch("creative.checked_source", return_value=Path("fixture.blend"))
    @patch("plate_adapter.resolve")
    def test_plate_and_segment_keys_use_effective_backend(self, resolve_device, source, version):
        project = json.loads((ROOT / "projects/encounter.json").read_text())
        scene, = project["scenes"]

        def key(backend, request, identity, fallback=None):
            resolve_device.return_value = dict(backend=backend, requested=request,
                                               identity=identity, fallback=fallback)
            with tempfile.TemporaryDirectory() as folder:
                plates = Plates(project, "balanced", folder)
                segment = dict(type="scene", scene=0, start_frame=0, frames=1)
                segment_key = segment_fingerprint(SceneCache(folder), project, segment, {"plates": plates})
                return plates.keys(scene)[0], segment_key

        cpu = key("cpu", "cpu", {"architecture": "fixture"})
        self.assertEqual(cpu, key("cpu", "auto", {"architecture": "fixture"}, "no usable GPU"))
        cuda = key("cuda", "cuda", {"fingerprint": "example", "driver": ["1"]})
        optix = key("optix", "optix", {"fingerprint": "example", "driver": ["1"]})
        self.assertEqual(len({cpu[0], cuda[0], optix[0]}), 3)
        self.assertEqual(len({cpu[1], cuda[1], optix[1]}), 3)
        self.assertNotEqual(cuda, key("cuda", "cuda", {"fingerprint": "example", "driver": ["2"]}))

    def test_worker_enables_exactly_one_gpu_and_excludes_cpu(self):
        cpu = SimpleNamespace(id="CPU", name="CPU", type="CPU", use=True)
        first = SimpleNamespace(id="first", name="Example", type="OPTIX", use=False)
        second = SimpleNamespace(id="second", name="Example", type="OPTIX", use=True)
        prefs = SimpleNamespace(get_devices_for_type=lambda backend: [cpu, first, second])
        fake_bpy = SimpleNamespace(context=SimpleNamespace(
            preferences=SimpleNamespace(addons={"cycles": SimpleNamespace(preferences=prefs)})))
        spec = importlib.util.spec_from_file_location(
            "cycles_devices_fixture", ROOT / "renderers/blender/cycles_devices.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"bpy": fake_bpy, "_cycles": SimpleNamespace()}):
            spec.loader.exec_module(module)
        scene = SimpleNamespace(render=SimpleNamespace(), cycles=SimpleNamespace())
        selected = module.select(scene, "optix")
        self.assertEqual((prefs.compute_device_type, scene.cycles.device), ("OPTIX", "GPU"))
        self.assertTrue(first.use)
        self.assertFalse(cpu.use)
        self.assertFalse(second.use)
        self.assertEqual(selected["name"], "Example")
        self.assertNotEqual(selected["fingerprint"], first.id)
        self.assertIsNone(module.select(scene, "cpu"))
        self.assertEqual(scene.cycles.device, "CPU")
