import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from quality import cer, match_gain, chinese_cer, loudness_ok, match_audio
from synthesize import inspect_audio
import hashlib
import shutil
import subprocess
import tempfile

class TestQuality(unittest.TestCase):
    def test_cer(self):
        self.assertEqual(cer("你好，世界！","你好世界"),0)
        self.assertEqual(cer("你好世界","你坏世界"),0.25)
        self.assertEqual(cer("你好",""),1)
    def test_gain(self):
        self.assertAlmostEqual(match_gain(-21.9,-7.09),1.9)
        self.assertEqual(match_gain(-24,-2),1)
        with self.assertRaises(ValueError): match_gain(float("inf"),-2)

    def test_chinese_script(self):
        self.assertEqual(chinese_cer("真正的进步","真正的進步"),0)
        self.assertEqual(chinese_cer("哪些事情","那些事情"),0.25)
        self.assertEqual(chinese_cer("解决问题","解決問題"),0)

    def test_loudness_gate(self):
        self.assertFalse(loudness_ok({"integrated_lufs":-22.07,"true_peak_dbtp":-1}))
        self.assertFalse(loudness_ok({"integrated_lufs":-20,"true_peak_dbtp":-0.9}))
        self.assertTrue(loudness_ok({"integrated_lufs":-19.99,"true_peak_dbtp":-1.2}))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_peak_limited_audio(self):
        # Quiet sustained tone with a short loud peak: static gain cannot hit both gates.
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"source.wav"
            dst=Path(tmp)/"matched.wav"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                "aevalsrc=0.045*sin(2*PI*440*t)+if(between(t\\,3\\,3.025)\\,0.70*sin(2*PI*660*t)\\,0):s=24000:d=12",
                "-c:a","pcm_s16le",str(src)],check=True)
            original=inspect_audio(src)
            self.assertGreater(-20-float(original["integrated_lufs"]),-1-float(original["true_peak_dbtp"]))
            result,method=match_audio(src,dst,original)
            self.assertEqual(method["method"],"dynamic_two_pass")
            self.assertTrue(loudness_ok(result),result)
            self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(),original["sha256"])
            self.assertAlmostEqual(result["duration_seconds"],original["duration_seconds"],places=2)
