import math
import random

from array import array
from pathlib import Path
from audio import SAMPLE_RATE, save_wav


# Har effect ki default duration seconds mein hai.
EFFECTS = {
    "whoosh": 0.8,
    "impact": 1.5,
    "riser": 3.0,
    "wind": 5.0,
    "rain": 5.0,
    "digital_pulse": 0.7
}


def generate_effect(name, duration=None, volume=0.65, seed=42):

    # Invalid inputs se engine ko protect karo.
    if name not in EFFECTS:
        raise ValueError("Unknown sound effect")

    if duration is None:
        duration = EFFECTS[name]

    if not 0.05 <= duration <= 30:
        raise ValueError("Invalid duration")

    if not 0 <= volume <= 1:
        raise ValueError("Invalid volume")

    count = round(duration * SAMPLE_RATE)

    # Same seed se har baar same sound generate hogi.
    rng = random.Random(seed)

    samples = array("h")
    low_noise = 0.0
    slow_noise = 0.0

    for i in range(count):

        t = i / SAMPLE_RATE
        p = i / (count - 1)

        # Random noise natural sound effects ka base hai.
        noise = rng.uniform(-1, 1)

        # Noise ko smooth karke alag frequency textures banao.
        low_noise += 0.08 * (noise - low_noise)
        slow_noise += 0.003 * (noise - slow_noise)

        high_noise = noise - low_noise

        if name == "whoosh":

            # Sound pehle badhegi, phir kam hogi.
            signal = (
                high_noise * 0.5 + low_noise
            ) * math.sin(math.pi * p) ** 2

        elif name == "impact":

            # Deep bass aur chhota noise burst.
            bass = math.sin(2 * math.pi * (48*t + 3*t/(t+0.08)))

            signal = (
                0.7 * bass * math.exp(-4*t)
                + 0.3 * noise * math.exp(-35*t)
            )

        elif name == "riser":

            # Frequency dheere-dheere badhegi.
            phase = 2 * math.pi * (
                120*t + 500*t*t/duration
            )

            signal = (
                0.5 * math.sin(phase)
                + 0.3 * high_noise
            ) * p ** 1.5

        elif name == "wind":

            # Smooth noise aur changing volume se hawa jaisa texture.
            gust = 0.6 + 0.4 * math.sin(2*math.pi*0.4*t)

            signal = (
                low_noise * 0.9 + slow_noise * 2
            ) * gust

        elif name == "rain":

            # High-frequency noise aur random droplets.
            drop = noise * 0.5 if rng.random() < 0.025 else 0

            signal = high_noise * 0.3 + drop

        else:

            # Technology-style descending electronic tone.
            phase = 2 * math.pi * (
                1000*t - 350*t*t/duration
            )

            signal = math.sin(phase) * math.exp(-5*t)

        # Smooth start aur end se unwanted clicks kam honge.
        attack = min(0.005, duration / 4)
        release = min(0.08, duration / 4)

        envelope = min(
            1.0,
            t / attack,
            (count - 1 - i) / (SAMPLE_RATE * release)
        )

        # Signal ko valid 16-bit PCM range mein rakho.
        value = round(signal * envelope * volume * 32767)

        samples.append(
            max(-32768, min(32767, value))
        )

    return samples


if __name__ == "__main__":

    # Sabhi effects ki reusable audio library banao.
    root = Path(__file__).resolve().parent.parent
    output = root / "output" / "sound-effects"

    output.mkdir(parents=True, exist_ok=True)

    for name in EFFECTS:

        samples = generate_effect(name)

        save_wav(samples, output / f"{name}.wav")

        print("Created:", name)

    print("Sound effects library:", output)
