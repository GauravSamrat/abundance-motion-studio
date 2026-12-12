# Run the AMS GPU benchmark in Colab

Use [notebooks/gpu_benchmark.ipynb](notebooks/gpu_benchmark.ipynb) and the prepared `ams-colab-source.tar.gz`. The source archive contains the benchmark, procedural scene generators, the one-shot encounter project, Python source dependencies, and the original licensed Mage and Fox GLBs with their credits and license files. Blender is a separate input. The archive contains no generated world, cache, weights, repository metadata or credentials.

The source archive is a local transfer input, not a checkpoint file. After the approved checkpoint is committed, create it from tracked files at the repository root:

```bash
git archive --format=tar.gz --prefix=ams/ HEAD > ams-colab-source.tar.gz
sha256sum ams-colab-source.tar.gz
```

Upload that archive and the separately verified Blender release to the private runtime. `git archive` does not include `.git`, untracked files, generated `output/`, caches or local settings. Do not commit the archive or Colab outputs.

## Prepare the runtime

1. Open Colab, choose **File → Upload notebook**, and upload `notebooks/gpu_benchmark.ipynb`. Keep the notebook private. Set **Runtime → Change runtime type → Hardware accelerator** to an available free NVIDIA GPU, then connect. [Colab runtime and limits](https://research.google.com/colaboratory/faq.html)
2. On your own machine, obtain the official Linux x64 `blender-4.2.18-linux-x64.tar.xz` and verify it against the corresponding `.sha256` published by Blender. This is the pinned candidate for this experiment. Keep the archive separate from the AMS source bundle. [Official release files and checksums](https://download.blender.org/release/Blender4.2/)
3. In Colab's **Files** pane, upload both archives to the session root `/content`. The exact defaults are `/content/ams-colab-source.tar.gz` and `/content/blender-4.2.18-linux-x64.tar.xz`. If a compatible Blender is already extracted in the runtime, set `BLENDER_BIN` to its executable in cell 1. The notebook uses the runtime's Pillow and Python with the `tarfile` data filter. The source dependency pin is included in `requirements.txt` for reference.
4. In **1. Unpack the source and Blender**, leave `GPU = "optix"` to reproduce the verified comparison or set it to `"cuda"` for a CUDA comparison. Run this cell. It hashes the source bundle, unpacks both local inputs when needed, and selects the Blender binary without installing anything.
5. Run **2. Record the hardware and check the scene build**. It records NVIDIA model, installed VRAM, driver and Cycles capabilities, then builds the source valley. Stop if the chosen backend or the world build fails. A listed device must still pass the benchmark's bounded Cycles kernel smoke test.
6. Run **3. Run the matched stills** once. It times one CPU still and one GPU still and samples whole-device VRAM usage once per second. CPU fallback is disabled for this experiment. Both use the same Blender binary, registered world digest, frame 12, camera, lighting, resolution, 20-sample cap, adaptive threshold 0.09, 3 total bounces, 1024 px texture cap and 120 s deadline per frame. The smoke render is part of setup overhead and may warm GPU driver caches.
7. Run **4. Compare images and save to Google Drive**. Authorize the mount when Colab prompts you. The cell saves the raw benchmark JSON, summary JSON, CPU PNG, GPU PNG, side-by-side image, VRAM samples and logs under `My Drive/AMS GPU Benchmarks/<UTC timestamp>-<backend>-<run ID>/`. Verify the folder exists in Drive, then disconnect the runtime. The notebook does not ask for repository tokens or keys.

The summary separates archive unpacking, hardware probing and world generation from the timed Blender jobs. It also records total benchmark elapsed time and estimates other overhead by subtracting both Blender job times. Input upload time is outside those measurements. VRAM capacity comes from `nvidia-smi`. Sampled VRAM peaks are whole-device usage and can miss short spikes. Host peak RSS is reported separately. Compare the PNGs at native size and use RGB mean absolute error and PSNR as measures of agreement with CPU output. The metrics do not rank visual quality.

## Blender compatibility

- **CPU** requires a Cycles-enabled Blender build with glTF import/export and NumPy available to Blender's own Python. The existing workspace verified Blender 4.0.2 on CPU. The official 4.2.18 Linux x64 package is the pinned Colab candidate. Verify it by running the notebook probes and source build. [Blender setup notes](GPU_RENDERING.md)
- **CUDA** requires a compatible NVIDIA GPU and driver visible to the Linux notebook process and CUDA support in the selected Cycles build. The 4.2 manual lists NVIDIA compute capability 3.0 or later. The actual driver and build must work with the assigned accelerator. The smoke render checks that combination. [Blender 4.2 GPU rendering manual](https://docs.blender.org/manual/es/4.2/render/cycles/gpu_rendering.html)
- **OptiX** additionally requires OptiX support in the Blender build. The 4.2 manual specifies NVIDIA compute capability 5.0 or later with driver 470 or newer. An assigned accelerator and a working CUDA backend do not establish that OptiX works. Run the explicit OptiX probe and smoke test. [Blender 4.2 GPU rendering manual](https://docs.blender.org/manual/es/4.2/render/cycles/gpu_rendering.html)
- **OpenImageDenoise** must be present in the Blender build, as reported by the probe. AMS uses CPU OpenImageDenoise on both runs when available. Otherwise both use the same guided bilateral compositor filter. Blender's GPU-accelerated OpenImageDenoise on NVIDIA requires compute capability 7.0 or later in the 4.2 manual. This experiment leaves that option off to keep the denoising path equivalent. [GPU rendering requirements](https://docs.blender.org/manual/es/4.2/render/cycles/gpu_rendering.html) · [Blender denoising settings](https://docs.blender.org/manual/en/4.2/render/cycles/render_settings/sampling.html)

## Verified result

The matched CPU and OptiX frames took **34.4373 s** and **5.9656 s**, respectively, for a **5.7726x** GPU frame speedup. The decoded RGB outputs measured **76.553 dB** PSNR and **0.0013918** MAE on the 8-bit scale. [Benchmark methodology](GPU_RENDERING.md#verified-cpu-and-optix-benchmark)

A separate actual Colab notebook run used an NVIDIA Tesla T4 with 15,360 MiB
installed VRAM, driver 580.82.07, Blender 4.2.18 LTS and OpenImageDenoise.
Its matched CPU and CUDA frame times were **32.6646 s** and **7.7761 s**;
job times were **35.306 s** and **10.377 s**. The reported frame speedup was
**4.20x**, with **76.269687 dB** PSNR and **0.0014887153** MAE. The VRAM
figure is device capacity, not peak usage. These CUDA results came from the
actual notebook output supplied for this checkpoint; the artifacts remain in
private Google Drive and were not rerun or locally verified. Treat the two
GPU comparisons as separate runs with separate CPU baselines.
