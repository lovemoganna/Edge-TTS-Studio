import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from quality import cer, match_gain, chinese_cer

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
