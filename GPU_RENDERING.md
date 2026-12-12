# Portable GPU rendering

AMS uses Cycles through the Blender executable on PATH. Creative renders prefer OptiX, then CUDA, then CPU. The verified OptiX benchmark rendered the Mage and Fox frame 5.7726x faster than CPU.

## Device selection

Set the device in a creative project's `creative.quality`. This example opts into CPU fallback for an explicit CUDA request.

```json
{"device": "cuda", "cpu_fallback": true}
```

| Setting | Behavior |
|---|---|
| `auto` (default) | Tries OptiX, then CUDA, then uses CPU if neither passes preflight. |
| `cpu` | Runs Cycles on the CPU without probing accelerators. |
| `cuda` or `optix` | Requires the selected backend. Falls back directly to CPU when `cpu_fallback` is true. |
| `gpu` | Tries OptiX, then CUDA. CPU fallback requires `cpu_fallback: true`. |

Use `python scripts/benchmark_devices.py --probe-only` to enumerate devices and OpenImageDenoise support. For GPU selection, AMS also starts an isolated Blender process for an 8×8 Cycles smoke render on one GPU. This checks driver and kernel startup before rendering the scene. Enumeration has a 15 s deadline and each candidate smoke run has a 45 s deadline. Runtime errors and timeouts during the actual scene render fail the job. To retry after a GPU loses access or runs out of memory, explicitly select CPU or free enough GPU memory.

Render reports record the requested device, effective backend and any CPU fallback reason. Plate keys include the effective backend and device identity, including the GPU fingerprint and NVIDIA driver version when available. Segment keys incorporate the plate keys. CPU fallbacks use the normal CPU key, and CUDA and OptiX use separate keys even on the same card.

## Blender and denoising

- Use a trusted Blender build with Cycles and working glTF import/export and NumPy in Blender's Python. The local Blender 4.0.2 package was verified for CPU. An official Linux Blender 4.2 LTS build is a candidate for notebook execution. Verify it with both the capability probe and the source world build before timing the scene. Newer builds may require scene compatibility changes. [AMS Blender setup](STABILIZATION.md) · [Blender 4.2 LTS GPU requirements](https://docs.blender.org/manual/es/4.2/render/cycles/gpu_rendering.html)
- For CUDA or OptiX, the Blender build must include that backend, and the NVIDIA device and driver must be visible inside the notebook runtime. Match the requirements to the exact Blender version and accelerator. A notebook accelerator assignment alone does not establish Cycles compatibility. [Blender 4.2 LTS GPU requirements](https://docs.blender.org/manual/es/4.2/render/cycles/gpu_rendering.html)
- OpenImageDenoise depends on Blender's build support. AMS uses CPU OpenImageDenoise on capable builds to keep CPU-versus-GPU render comparisons on the same denoising path. If the build lacks it, Balanced continues to use albedo- and normal-guided bilateral filtering. Selecting OptiX for rendering leaves the denoiser policy unchanged. [Blender denoising options](https://docs.blender.org/manual/en/4.2/render/cycles/render_settings/sampling.html)

## Notebook workflow

Open [gpu_benchmark.ipynb](notebooks/gpu_benchmark.ipynb) in a private Colab or Kaggle session. Use an existing writable checkout or extract a reviewed source archive to the session's temporary storage. The notebook can unpack an uploaded Blender release archive or use an existing executable. It uses the runtime’s Pillow and downloads nothing. For archive extraction, the notebook uses Python's `tarfile` data filter, which requires a Python version with that filter available.

Use the prepared source archive and [exact Colab instructions](COLAB_BENCHMARK.md). Keep the private notebook and its rendered outputs in an authorized workspace. The benchmark does not need repository credentials.

Check the provider's acceptable-use terms and current quota. Run the benchmark interactively with an available free accelerator and release the session when done. The workflow uses bounded subprocesses and no keep-alives, automatic resubmissions, paid resources or full animation renders. [Colab FAQ](https://research.google.com/colaboratory/faq.html) · [Colab terms](https://research.google.com/colaboratory/tos_v6.html) · [Kaggle GPU guidance](https://www.kaggle.com/docs/efficient-gpu-usage) · [Kaggle terms](https://www.kaggle.com/terms)

## Verified CPU and OptiX benchmark

After `python scripts/check_blender.py`, run `python scripts/benchmark_devices.py --gpu cuda` or `--gpu optix` in the same runtime. Each compares one CPU still with one GPU still using the same authored frame, exact world digest, Blender build, camera, lighting and Balanced settings. The benchmark provides the same 120 s frame budget to both jobs and disables CPU fallback. It uses fresh plate caches for timing and excludes device preflight and scene generation from the timed jobs. The GPU smoke render may warm driver caches. Frame time includes compositing and PNG writing. Job time includes Blender startup and scene loading. Linux peak RSS measures host process memory. Accelerator VRAM is outside this measurement.

The recorded OptiX comparison used one 640 × 360 Balanced frame. PSNR and MAE compare the decoded 8-bit RGB OptiX output with the CPU output.

| Measurement | Verified result |
|---|---:|
| CPU frame | 34.4373 s |
| OptiX frame | 5.9656 s |
| GPU frame speedup | 5.7726x |
| PSNR | 76.553 dB |
| MAE | 0.0013918 |

### Colab CUDA comparison

The actual Colab notebook output for a separate matched 640 × 360 Balanced
frame run reported an NVIDIA Tesla T4, 15,360 MiB installed VRAM,
driver 580.82.07, Blender 4.2.18 LTS and OpenImageDenoise. CPU and CUDA were
measured within that same run:

| Measurement | CPU | CUDA |
|---|---:|---:|
| Frame seconds | 32.6646 | 7.7761 |
| Blender job seconds | 35.306 | 10.377 |

The reported frame speedup was **4.20x**. Decoded RGB comparison measured
**76.269687 dB** PSNR and **0.0014887153** mean absolute error. The VRAM value
above is installed capacity; no peak or per-frame VRAM usage measurement was
provided. These figures were supplied from the actual Colab notebook output;
the output artifacts remain in private Google Drive and were not locally
rechecked for this checkpoint.

The OptiX and CUDA runs have separate CPU baselines. Do not compare their CPU
times directly or treat either single-frame result as a general performance
guarantee. The local CPU-only Codespaces run at 640 × 360 took **24.006 s**
per frame and **27.408 s** for the job, with **774,704 KiB** peak RSS. The
local probe reported zero CUDA and OptiX devices and no OpenImageDenoise; its
CPU PNG matched the previous Balanced still pixel for pixel. The still and
JSON evidence under `output/` is generated local data and is intentionally
excluded from this checkpoint.
