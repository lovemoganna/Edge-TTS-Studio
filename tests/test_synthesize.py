import unittest
from scripts.synthesize import settings, select_voices, SAMPLE

class TestConfig(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(settings({})["text"], SAMPLE)
        self.assertEqual(settings({})["voice"], "all-female")
    def test_reject_bad_values(self):
        for env in [{"TTS_RATE":"999%"},{"TTS_VOICE":"../x"},{"TTS_TEXT":"x"*5001},{"TTS_PITCH":"+31Hz"}]:
            with self.assertRaises(ValueError):
                settings(env)
    def test_live_catalog_filter(self):
        catalog = [{"ShortName":"zh-CN-ZNeural","Locale":"zh-CN","Gender":"Female"},{"ShortName":"zh-CN-ANeural","Locale":"zh-CN","Gender":"Female"},{"ShortName":"zh-CN-MNeural","Locale":"zh-CN","Gender":"Male"},{"ShortName":"zh-TW-TNeural","Locale":"zh-TW","Gender":"Female"}]
        self.assertEqual(select_voices(catalog,"all-female"),["zh-CN-ANeural","zh-CN-ZNeural"])
        self.assertEqual(select_voices(catalog,"zh-CN-MNeural"),["zh-CN-MNeural"])
        with self.assertRaises(ValueError):
            select_voices(catalog,"unknown")

if __name__ == "__main__":
    unittest.main()
