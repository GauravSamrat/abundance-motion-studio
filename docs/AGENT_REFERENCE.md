# Abundance Motion Studio - Agent Rules

## Working Style & Minimal Context

- User runs all commands in PowerShell. Never edit repo files directly.
- Deliver changes as ONE ASCII-safe PowerShell command block per step + 2-line Hinglish explanation + expected output.
- Default is code-only mode: do not run shell, tests, renders, image checks, or TTS unless explicitly asked.
- Only read exact file paths and line ranges/functions requested. Do not list directories or explore unrelated files.
- Keep shell outputs short and filtered. Keep replies short (Hinglish).
- Preserve existing modified/untracked work. Never run destructive git commands.

## Encoding

- PowerShell 5.1 mangles non-ASCII piped into Python. Keep commands ASCII-only.
- Hindi text: write UTF-8 files or use `\uXXXX` escapes; never pipe Devanagari through stdin.
- No BOM in `.cmd` files. UTF-8 for `.json`/`.py`/`.md`.

## Environment

- Python venv: `custom_clips\02_copper_current\.venv\Scripts\python.exe` (supertonic, soundfile, numpy, PIL, onnxruntime). `ffmpeg` on PATH.
- Detailed architecture (Ep01/Ep02, Studio UI, Recipe/Live Edit, Academy A1, Website A2, Episode C5) is in `docs/AGENT_REFERENCE.md` — read it only when the task touches those modules.
