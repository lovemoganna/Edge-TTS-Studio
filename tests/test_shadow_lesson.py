import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from shadow_lesson import parse_request, read_added_request, word_error_rate

ID = 'lesson-' + 'a' * 24
GOOD = {'schema': 2, 'id': ID, 'sentences': ['I had an egg and tofu pudding.', 'Then I took a walk.'],
        'voice': 'en-US-AvaNeural', 'rate': '-5%', 'pitch': '+0Hz', 'volume': '+0%'}

class ValidationTests(unittest.TestCase):
    def test_valid_request(self):
        self.assertEqual(parse_request(json.dumps(GOOD).encode(), ID)['voice'], 'en-US-AvaNeural')
    def test_chinese_voice_rejected(self):
        data = dict(GOOD, voice='zh-CN-YunxiNeural')
        with self.assertRaisesRegex(ValueError, 'English'):
            parse_request(json.dumps(data).encode(), ID)
    def test_more_than_max_sentences(self):
        data = dict(GOOD, sentences=['hello'] * 41)
        with self.assertRaisesRegex(ValueError, '40'):
            parse_request(json.dumps(data).encode(), ID)
    def test_multiline_sentence_rejected(self):
        data = dict(GOOD, sentences=['Hello\nworld'])
        with self.assertRaisesRegex(ValueError, 'sentence'):
            parse_request(json.dumps(data).encode(), ID)
    def test_extra_fields_rejected(self):
        data = dict(GOOD, token='must-not-leak')
        with self.assertRaisesRegex(ValueError, 'fields'):
            parse_request(json.dumps(data).encode(), ID)
    def test_wrong_id_rejected(self):
        with self.assertRaisesRegex(ValueError, 'identity'):
            parse_request(json.dumps(GOOD).encode(), 'lesson-' + 'b'*24)
    def test_bad_rate_rejected(self):
        data = dict(GOOD, rate='-99%')
        with self.assertRaisesRegex(ValueError, 'rate'):
            parse_request(json.dumps(data).encode(), ID)
    def test_wer(self):
        self.assertEqual(word_error_rate('I had an egg.', 'I had an egg'), 0)
        self.assertAlmostEqual(word_error_rate('I had an egg.', 'I had egg'), .25)
    @patch('shadow_lesson.subprocess.run')
    def test_owner_create_only(self, run):
        run.return_value.stdout = 'A\tlessons/'+ID+'.json\n'
        e = dict(ref='refs/heads/main', forced=False, deleted=False,
                 sender={'id': 31183446}, before='a'*40, after='b'*40)
        self.assertEqual(read_added_request(e), (ID, 'b'*40))
        run.return_value.stdout = 'M\tlessons/'+ID+'.json\n'
        with self.assertRaisesRegex(ValueError, 'create-only'):
            read_added_request(e)
        run.return_value.stdout = 'A\tlessons/'+ID+'.json\n'
        e['sender']['id'] = 2
        with self.assertRaisesRegex(ValueError, 'owner'):
            read_added_request(e)

if __name__ == '__main__':
    unittest.main()
