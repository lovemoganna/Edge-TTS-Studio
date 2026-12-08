import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from scripts.web_request import parse_request,added_request

class TestRequest(unittest.TestCase):
    def setUp(self):
        self.data=dict(schema=1,id="web-test-001",text="真实测试",voice="zh-CN-XiaoxiaoNeural",rate="-5%",pitch="+0Hz",volume="+0%")
        self.event=dict(ref="refs/heads/main",sender={"id":31183446},before="a"*40,after="b"*40)
    def test_valid(self):
        self.assertEqual(parse_request(json.dumps(self.data),self.data["id"]),self.data)
    def test_reject(self):
        for patch in ({"id":"another-id"},{"text":""},{"text":"x"*5001},{"voice":"../x"},{"rate":"+99%"},{"schema":2},{"extra":1}):
            with self.assertRaises(ValueError):
                parse_request(json.dumps({**self.data,**patch}),self.data["id"])
    def test_create_only(self):
        with patch("scripts.web_request.subprocess.run",return_value=SimpleNamespace(stdout="A\trequests/web-test-001.json\n")):
            self.assertEqual(added_request(self.event),("web-test-001","b"*40))
        for change in ("M\trequests/web-test-001.json\n","D\trequests/web-test-001.json\n","A\trequests/web-test-001.json\nA\tREADME.md\n"):
            with patch("scripts.web_request.subprocess.run",return_value=SimpleNamespace(stdout=change)):
                with self.assertRaises(ValueError): added_request(self.event)
    def test_owner(self):
        with self.assertRaises(ValueError): added_request({**self.event,"sender":{"id":1}})
