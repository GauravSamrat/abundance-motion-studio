import sys
import unittest

from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "src")
)

from sound_effects import generate_effect, EFFECTS
from audio import SAMPLE_RATE


class TestSoundEffects(unittest.TestCase):

    def test_all_effects(self):

        for name in EFFECTS:

            with self.subTest(effect=name):

                samples = generate_effect(name, duration=0.2)

                # Duration aur PCM range verify karo.
                self.assertEqual(len(samples), SAMPLE_RATE // 5)
                self.assertLessEqual(max(samples), 32767)
                self.assertGreaterEqual(min(samples), -32768)

                # Sound silent nahi honi chahiye.
                self.assertTrue(any(samples))

                # Smooth starting aur ending verify karo.
                self.assertEqual(samples[0], 0)
                self.assertEqual(samples[-1], 0)

    def test_deterministic(self):

        # Same input se same output milna chahiye.
        self.assertEqual(
            generate_effect("whoosh", 0.2),
            generate_effect("whoosh", 0.2)
        )

    def test_invalid_effect(self):

        with self.assertRaises(ValueError):
            generate_effect("unknown")

    def test_mute(self):

        self.assertFalse(any(
            generate_effect("impact", 0.2, volume=0)
        ))


if __name__ == "__main__":
    unittest.main()
