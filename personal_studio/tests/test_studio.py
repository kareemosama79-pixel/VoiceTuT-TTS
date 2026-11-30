import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf

class StudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        spec = importlib.util.spec_from_file_location("studio", Path(__file__).resolve().parents[1] / "app.py")
        self.studio = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.studio)
        self.audio = Path(self.tmp.name) / "tone.wav"
        sf.write(self.audio, 0.2 * np.sin(2 * np.pi * 440 * np.arange(96000) / 24000), 24000)

    def save(self, style, text):
        self.studio.save_profile(style, str(self.audio), text, True, True)

    def test_profiles_persist_independently(self):
        self.save("default", "صوتي")
        self.save("ad", "إعلان")
        self.assertEqual(self.studio.load_profile("default")[1], "صوتي")
        self.assertEqual(self.studio.load_profile("ad")[1], "إعلان")
        previous = self.studio.load_profile("ad")[0]
        self.save("ad", "إعلان جديد")
        self.assertFalse(previous.exists())
        self.studio.delete_profile("ad")
        self.assertIsNone(self.studio.load_profile("ad"))
        self.assertTrue(self.studio.load_profile("default")[0].exists())

    def test_generation_reuses_reference(self):
        self.save("default", "صوتي")
        calls = []
        class FakeModel:
            sampling_rate = 24000
            def stream(self, text, **kwargs):
                calls.append(kwargs)
                yield 24000, np.zeros(2400, dtype=np.float32)
                yield 24000, np.zeros(2400, dtype=np.float32)
        with patch.object(self.studio, "get_model", return_value=FakeModel()):
            result = self.studio.generate("نص جديد", "default", 1.0, 32, 2.0, False, "arz", progress=lambda *a, **kw: None)
        self.assertEqual(sf.info(result[0]).frames, 4800)
        self.assertEqual(calls[0]["ref_text"], "صوتي")
        self.assertEqual(calls[0]["ref_audio"], str(self.studio.load_profile("default")[0]))
        self.assertIsNone(result[2])

if __name__ == "__main__":
    unittest.main()
