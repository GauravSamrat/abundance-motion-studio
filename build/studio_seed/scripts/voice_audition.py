import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from narration import generate_narration
from tts import PROVIDERS

# Har language mein same sentence rakhenge,
# taaki voices ki quality compare karna easy ho.
scripts = {
    "hindi": "हर नई शुरुआत एक छोटे से कदम से होती है।",
    "english": "Every great creation begins with a small idea."
}

output = ROOT / "output" / "voice-audition"
output.mkdir(parents=True, exist_ok=True)

# Model aur voice bank available hain ya nahi.
provider = PROVIDERS["kokoro"]
provider.identity()

passed = 0
failed = 0

for language, text in scripts.items():

    for voice in provider.voice_ids[language]:

        path = output / f"{voice}.wav"

        try:
            # Existing cache dobara generation se bachayega.
            report = generate_narration(
                text=text,
                output=path,
                language=language,
                provider="kokoro",
                voice=voice,
                speed=145,
                cache_dir=ROOT / "cache" / "narration"
            )

            passed += 1

            print(
                f"PASS: {voice}",
                "| Cache:", report.get("cache_hit", False),
                flush=True
            )

        except Exception as error:
            failed += 1
            print(f"FAIL: {voice} | {error}", flush=True)

print(f"\nPassed: {passed} | Failed: {failed}")
print("Samples:", output)

if failed:
    sys.exit(1)
