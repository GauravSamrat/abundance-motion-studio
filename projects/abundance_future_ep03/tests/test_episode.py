import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ep03lib"))
sys.dont_write_bytecode = True
import numpy as np
import make_episode
import narration


class EpisodeTests(unittest.TestCase):
    def test_transitions_never_eat_speech(self):
        items, _, _ = make_episode.timeline_for(make_episode.load_shots())
        spoken = [s for s in items if s["narration"]]
        for a, b in zip(spoken, spoken[1:]):
            self.assertGreaterEqual(b["start"] + b["lead"] - (a["start"] + a["lead"] + a["speech"]), 0.398, a["id"])

    def test_quiet_final_syllable_is_kept(self):
        sr = 24000
        loud = np.sin(np.linspace(0, 2000, sr)) * 0.8
        soft = np.sin(np.linspace(0, 400, sr // 5)) * 0.01  # 1.25 % of peak
        out = narration.clean(np.concatenate([loud, soft, np.zeros(sr)]), sr)
        self.assertGreaterEqual(len(out) / 48000, 1.2 + narration.TAIL_KEEP - 0.01)

    def test_cut_detector(self):
        sr = 24000
        tone = np.sin(np.linspace(0, 2000, sr))
        self.assertTrue(narration.looks_cut(tone, sr))
        self.assertFalse(narration.looks_cut(np.concatenate([tone, np.zeros(2000)]), sr))


if __name__ == "__main__":
    unittest.main()
