# Foundation stabilization report

This update supersedes the environment findings in [the initial audit](ENGINEERING_AUDIT.md). The results below come from a CPU Codespace. Paths under output are local, ignored evidence. The original media, model and scenes were left in place. No full animation render, release or publication was performed.

## Current foundation checkpoint evidence

The standard regression suite completed with **58 tests passed and one
optional Kokoro test skipped**. Focused isolated-workspace checks also passed.
Two clean world builds used the same source fingerprint/build key and matched
on canonical scene data and GLB output. The native Blender `.blend` files did
not have identical byte hashes because Blender serialization includes
process-specific values; each build manifest verifies its own exact outputs.

One bounded Mage-and-Fox preview was produced in the isolated verification
workspace. The retained local outputs are
`output/milestones/mage-and-fox.png` (310,797 bytes) and
`output/milestones/mage-and-fox.glb` (440,952 bytes). They are generated
artifacts, not checkpoint inputs. No full animation or expensive benchmark was
repeated while preparing this checkpoint.

The historical measurements below describe the earlier stabilization run;
they are retained as evidence, not claimed as measurements from the latest
clean-workspace checkpoint.

## Historical stabilization measurements

**45 tests passed, no skips** in 25.89 seconds with AMS_TEST_KOKORO=1. The 41 baseline tests also passed in the recovered environment. New tests cover road heading, Python cache bypass, ambiguous visual reuse and offline GSAP staging. Blender and Chrome were exercised separately.

| Fresh operation | Wall s | CPU s | Peak MiB | Result |
|---|---:|---:|---:|---|
| Valley rebuild through GLB re-import | 38.81 | 51.68 | 279 | 21 MiB including intermediate blends and five stills |
| Python Universal Renderer with Kokoro | 6.33 | 4.31 | 261 | 12 frames at 12 fps, 27,037 bytes |
| Strict Bodhloom render with Universal Renderer | 7.60 | 5.09 | 167 | 8 frames at 1 fps, 283,432 bytes |
| Headless Three.js playback | 2.49 | 0.79 | 100 | 800×450 WebGL drawing buffer, changing screenshots |
| Full regression suite | 26.24 | 23.75 | 298 | English and Hindi synthesis included |

Linux child resource usage supplied CPU time (user plus system) and maximum resident set size. Peak is the largest individual reported process, not total simultaneous process memory. Times include startup, vary with load and should not be extrapolated to final quality. Two CPUs, 7.8 GiB RAM, no detected GPU. Chromium used software rendering. Existing model weights, browser, CLI, Python 3.12 environment and Ubuntu NumPy archive were reused. Only Three.js required a new package download (33 MiB installed). The extracted Blender dependency occupies 28 MiB.

### Blender

Run `python scripts/check_blender.py` from the root with Pillow and Blender on PATH. It hashes the declared source files and Blender version, then builds or reuses `output/worlds/<build-key>/`. The manifest records input and artifact hashes; `output/worlds/active.json` registers the current environment and generated Fox GLB. Existing output folders are not overwritten or deleted. Every Blender stage has a 60-second ceiling. Intermediate stills are skipped; `python scripts/check_encounter.py` performs one bounded Mage-and-Fox preview after ensuring the world exists. Direct stage scripts retain previews by default and use Blender-relative render paths. Set `AMS_BLENDER_OUTPUT` when running an individual stage. Use trusted scenes only.

The valley generator uses a fixed random seed and a dependency list that includes the Blender version. Repeated clean builds produced matching canonical scene data and GLB output in this environment, although Blender's `.blend` files were not byte-identical because their serialization contains process-specific pointer values. The manifest stores and verifies each build's exact file hashes; it does not treat the native scene hash as a cross-run semantic identity.

Tested Blender 4.0.2, glTF 2.0 add-on enabled, CPU Cycles, two threads, Blender Python 3.12.3 and NumPy 1.26.4. Prefer a Blender distribution with NumPy bundled. The optional `AMS_BLENDER_NUMPY_PATH` fallback accepts a compatible `site-packages` or `dist-packages` directory containing `numpy/`; the helper supports this only on Linux and Blender Python 3.12. It is not a portable dependency installer, does not support Windows, macOS or other Blender Python ABIs, and must not point at Kokoro's NumPy 2 environment.

```bash
mkdir -p cache/blender
work=$(mktemp -d)
(cd "$work" && apt-get download 'python3-numpy=1:1.26.4+ds-6ubuntu1')
dpkg-deb -x "$work"/python3-numpy*.deb cache/blender
export AMS_BLENDER_NUMPY_PATH="$PWD/cache/blender/usr/lib/python3/dist-packages"
python scripts/check_blender.py
```

Verified terrain, linked trees, flythrough and living-nature stage execution, village, sunset, imported skinned fox and frame 12 of the 24-frame journey. The source fox faced −Y while its controller moved along +Y. The controller now follows the road tangent. Sizing ignores unskinned helper geometry. The final test checks head direction, moving bones and travel on frames 1, 5, 12 and 24. No foot locking or gait-speed validation. Sunset is the tested atmosphere preset. This build lacks OpenImageDenoise and Draco. Previews are noisy and the GLB is uncompressed.

### GLB and browser

The first scene export split controller and skeletal channels into separate animations. Blender activated only one on import. Disabling per-object clip splitting preserved both in a single baked shot. The clean re-import used 12 fps. Maximum world-space differences on four samples were 0.00000048 m for rig translation and 0.00000096 m for deformed mesh bounds. These checks do not prove vertex-for-vertex equivalence.

* 576 triangles, 24 joints, skin weights, UVs and fox_material survived. The 1024×1024 embedded base-color image matched the original decoded RGBA SHA-256. Metallic stayed zero. Roughness changed from 0.58 to 0.5799999833. Blender added normals.
* The 156,772-byte [journey GLB](output/valley-oaggsj4o/journey.glb) contains one two-second walk with travel. Survey, Run, editable NLA tracks, camera and environment are omitted. Keep the original GLB for reusable clips and the blend for authoring. [Round-trip samples](output/valley-oaggsj4o/journey.json) and [browser capture](output/valley-oaggsj4o/browser.png).
* Fox model by PixelMannen (CC0), rig and animation by tomkranis, conversion by @AsoboStudio and @scurest ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Changes include scale, heading, road travel and baked animation. Retain [credits](assets/characters/fox/CREDITS.md) and [license](assets/characters/fox/LICENSE.md) with derivatives.

The [Khronos glTF specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins) defines joint and inverse-bind ordering. The viewer uses [GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html) for the binary and [AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html) for time control. Three.js 0.180.0 is pinned in preview/package-lock.json.

```bash
# Only needed when preview/node_modules is absent
npm ci --prefix preview --ignore-scripts --no-audit --no-fund
python -m http.server 8765 --bind 127.0.0.1 --directory preview
```

Open http://127.0.0.1:8765 and choose journey.glb. On Codespaces use private port forwarding. The viewer targets this single textured skinned clip. Reload to select another file. The file stays local. For automation use Node 24.22.2 and puppeteer-core 25.19.0 from the existing HyperFrames install. Set NODE_PATH to its node_modules and HYPERFRAMES_BROWSER_PATH to the absolute Chrome headless shell executable (tested 158.0.8127.107). With the server running, pass a new screenshot path to `node preview/check.mjs path/to/journey.glb path/to/new.png`. The test verifies metadata and distinct canvas screenshots after playback. A blank canvas initially passed metadata alone. The final capture was visually checked. The normal launch keeps Chrome sandboxing. This restricted container required outside-sandbox approval and AMS_CONTAINER_CHROME=1 for the isolated trusted browser test, which disables the Chrome sandbox and enables software WebGL. Avoid that option for untrusted content.

### Speech and rendering

Use Python 3.12.3 for the optional voice environment, FFmpeg/ffprobe 6.1.1 and eSpeak NG. Select or create an environment for the voice dependencies; interpreter locations vary by host. The default Python 3.14 environment still lacks the neural runtime. [Voice setup](VOICE.md) includes the model URLs and SHA-256 hashes. Existing cache/kokoro files matched. Skip the downloads when they match.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-kokoro.txt
AMS_TEST_KOKORO=1 .venv/bin/python -m unittest discover -s tests -v
```

On Windows use py -3.12 and .venv/Scripts/python.exe. Direct dependencies are pinned, not every transitive wheel. The real tests generated fresh English and Hindi audio without a speech cache. The [Python smoke video](output/stable.MgbcXYcI/speech.mp4) used af_heart and peaked at −8.3 dB. The other ten audition voices were not resynthesized.

For HyperFrames use Node 24.22.2 and CLI 0.10.37. Prefer the existing installation. On a clean system install hyperframes@0.10.37 locally with npm and provision compatible Chrome separately. Set AMS_HYPERFRAMES_BIN to its absolute executable and HYPERFRAMES_BROWSER_PATH to the browser binary. On Windows use the local npm .cmd shim. On this host the following paths resolve the tested versions.

```bash
export AMS_HYPERFRAMES_BIN="$HOME/.npm/_npx/702923228c2ce1e6/node_modules/.bin/hyperframes"
export HYPERFRAMES_BROWSER_PATH="$HOME/.hyperframes-cache/chrome/chrome-headless-shell/linux-158.0.8127.107/chrome-headless-shell-linux64/chrome-headless-shell"
```

The explicit browser path avoids the failed shared-cache installer. The runner stages the matching GSAP 3.14.2 bundle from HyperFrames locally for Bodhloom, leaves source HTML untouched, uses one low-memory worker and enables strict lint. Other remote assets are not automatically localized. The CLI fell back to screenshot capture. The [strict proof](output/stable.MgbcXYcI/ad-final-proof.mp4) has eight distinct decoded frames and zero measured stream duration mismatch. The soundtrack was reused. A separate four-frame GSAP test also showed motion. Production 24 fps rendering remains untested.

Use `python scripts/render_project.py CONFIG --fresh` with repository-relative inputs and a new destination. For a bounded Bodhloom check copy projects/bodhloom_universal.json to a new config and set fps to 1 and output to an unused MP4. Python configs accept output_dir and --fresh passes --no-cache for both scenes and narration. For HyperFrames, --fresh always renders to a new temporary video. An existing visual without an explicit choice now raises an error. --reuse deliberately muxes the supplied visual and labels it existing-unverified. The reuse check retained 192 frames with 0 ms duration mismatch. A failed invocation can leave a previous destination intact. Require success status and check the reported source. No automatic visual freshness inference or Blender dispatch.

## Next milestone

Automate these same bounded checks in a clean, version-pinned worker before adding engines. Verify one Windows run and one GPU-backed frame against the CPU fixture, then measure foot contact over the walk cycle. Retain unique output paths and artifact hashes. Treat Windows, other Blender versions and GPU acceleration as unverified until tested.
