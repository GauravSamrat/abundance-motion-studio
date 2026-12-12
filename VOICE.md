# Local narration in AMS v0.4.1

Add one of these objects to `audio.tracks`. The first uses the optional
Kokoro provider. The second plays a recording relative to the project file.

```json
[
  {
    "role": "narration", "provider": "kokoro", "voice": "female",
    "language": "hindi", "speed": 145, "segment": true, "pause": 0.25,
    "text": "एक छोटा सा कदम आपकी दुनिया बदल सकता है। आज ही अपनी यात्रा शुरू करें।",
    "processing": {"eq": true, "compression": true, "normalize": true, "limit": true}
  },
  {"role": "narration", "mp3": "takes/english.mp3", "start": 7, "gain": 0.9}
]
```

- Omit `provider` or set it to `espeak-ng` for the lightweight fallback.
  Explicit Kokoro requests fail clearly if a dependency is missing so a
  client render cannot silently switch voices. No runtime model downloads.
- Use `voice` values `default`, `female` or `male`. Kokoro uses af_heart
  and am_michael for English, hf_alpha and hm_omega for Hindi, with the
  female voice as default. eSpeak uses its language default or f3/m3
  variations for English, Hindi and Bengali.
- Speed is an integer from 80 to 250. eSpeak interprets it as words per
  minute. Kokoro uses speed divided by 150 as a tempo multiplier.
  Omit pitch for Kokoro. Only eSpeak accepts changes from the default 50.
- Segmenting splits on newlines and whitespace following . ! ? or ।.
  A nonzero pause enables segmentation and adds 0–10 seconds of silence
  between parts, in addition to natural pauses. Check abbreviations.
  Keep Kokoro parts under 501 phonemes and narration under 300 seconds.
- Use `wav` or `mp3` for recorded narration. FFmpeg downmixes and converts
  to 48 kHz mono PCM. Text settings apply only to synthesized speech.
- Processing flags default to false and apply to the narration track before
  gain, ducking and mixing. EQ removes lows below 75 Hz and adds 2 dB
  around 3 kHz. Compression uses a 3:1 ratio. Single-pass loudnorm targets
  −16 LUFS and −2 dBTP. The final voice limiter caps sample peaks around
  −1 dBFS. Short clips may miss the target. Check the finished mix
  separately for delivery loudness and AAC true peaks.
- Cached renders store unprocessed PCM under `<cache-dir>/narration/`.
  The key includes exact text, language, provider, voice, speed, pitch,
  segmentation, pause and engine identity. Kokoro includes model and
  voice bank SHA-256 hashes. eSpeak reports its version and data path.
  Changes to timing, gain or processing reuse the speech. Use `--no-cache`
  to bypass both caches. Scene pruning excludes narration WAVs, which
  can contain sensitive scripts. Remove them separately when appropriate.

## Optional Kokoro CPU setup

Use Python 3.12 in an isolated environment. The pinned Kokoro wrapper
requires Python 3.10–3.13. The default AMS environment stays lightweight.
Install FFmpeg and FFprobe on PATH. For the full test suite also install
eSpeak NG. From the repository root on Linux with Python venv support:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-kokoro.txt
mkdir -p cache/kokoro
base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
curl -fL "$base/kokoro-v1.0.int8.onnx" -o cache/kokoro/kokoro-v1.0.int8.onnx
curl -fL "$base/voices-v1.0.bin" -o cache/kokoro/voices-v1.0.bin
sha256sum cache/kokoro/kokoro-v1.0.int8.onnx cache/kokoro/voices-v1.0.bin
AMS_TEST_KOKORO=1 .venv/bin/python -m unittest discover -s tests -v
```

Hashes measured on the tested [ONNX release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0)
in the same order, for reproducibility:

```text
6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb
bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
```

Set `AMS_KOKORO_DIR` before starting AMS to use another model directory.
Run the usual render command with the optional environment's Python.
ONNX Runtime uses two intra-op CPU threads. The wrapper also uses NumPy,
phonemizer-fork and the eSpeak NG library via espeakng-loader for phonemes.

## CPU measurements

One cold process per sample, Python 3.12 on Linux, 2 logical CPUs,
no GPU. Each script had two sentences, speed 145 and 250 ms added pause.
The English script was “One small step can change the way you see the world.
Start your journey today.” The Hindi script appears above. Each range spans
the two voice selections. Generation includes model loading. CPU time and
peak process-tree RSS cover the whole run including one cache hit. RSS was
sampled about every 10 ms and shared pages may count twice.

| Provider | Audio seconds | Cold generation seconds | CPU seconds | Peak RSS MiB |
|---|---:|---:|---:|---:|
| eSpeak, both languages | 5.76–6.53 | 0.24–0.36 | 0.34–0.37 | 72–75 |
| Kokoro English | 4.45–4.99 | 5.74–6.32 | 8.28–9.09 | 345–356 |
| Kokoro Hindi | 6.25–6.39 | 9.34–13.24 | 11.38–12.09 | 636–659 |

Same-process cache hits took 3–5 ms for Kokoro and 12–19 ms for eSpeak.
Model plus voice bank used 120,575,669 bytes. The test Python environment
used about 249 MiB separately. Machine load varied. These short tests
do not predict peak usage on long scripts.

## Commercial use and alternatives

- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) permits commercial
  use under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0).
  Check the [voice list](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)
  for quality differences. Audition brand names, Hindi pronunciation,
  pacing and short phrases with a fluent listener before client delivery.
- The [ONNX wrapper](https://github.com/thewh1teagle/kokoro-onnx) is MIT.
  [phonemizer-fork](https://pypi.org/project/phonemizer-fork/) is GPLv3+
  and [eSpeak NG](https://github.com/espeak-ng/espeak-ng) uses GPLv3
  with additional component licenses. [FFmpeg](https://ffmpeg.org/legal.html)
  terms vary with the build. Commercial use and redistribution carry
  different obligations. Check notices, source and copyleft requirements
  before distributing an integrated runtime. Model licensing alone cannot
  clear rights to scripts, recorded performances or implied endorsements.
- [AI4Bharat Indic Parler](https://huggingface.co/ai4bharat/indic-parler-tts)
  is a future candidate for Hindi, Bengali and description-controlled
  expressivity, speaking rate and pitch. The card lists Apache 2.0.
  Its [weights alone](https://huggingface.co/ai4bharat/indic-parler-tts/tree/main)
  are 3.75 GB and the reference stack uses PyTorch, Transformers and
  Parler-TTS. Evaluated from documentation only. No install or performance
  claims. Test separately before adding that footprint to AMS.
