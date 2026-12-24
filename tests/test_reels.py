import json
import os
import unittest
from unittest.mock import Mock, patch
import studio

class ReelTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="demo", account="gym", date="2026-12-25", title="Demo",
                        video_url="", caption="Demo", approved=True, licensed_media=True,
                        sources=["https://www.example.org"], scenes=[["Test","Copy"]]*4)

    def test_no_ambiguous_input(self):
        studio.validate_queue([self.row])
        self.row["video_url"]="https://example.org/a"
        with self.assertRaises(studio.StudioError):
            studio.validate_queue([self.row])

    def test_direct_upload(self):
        with patch.dict(os.environ,{"GYM_IG_TOKEN":"test","GYM_IG_USER_ID":"123"}), \
                patch("reels.render",side_effect=lambda q,p:p.write_bytes(b"mock")), \
                patch("http.client.HTTPSConnection") as conn:
            client=studio.Instagram("gym")
            client.request=Mock(return_value={"id":"444"})
            response=conn.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=b'{"success":true}'
            self.assertEqual(client.create(self.row),"444")
            self.assertEqual(client.request.call_args.args[2]["upload_type"],"resumable")
            response.status=403
            with self.assertRaises(studio.StudioError): client.create(self.row)

    def test_ai_draft_requires_review(self):
        from draft import rewrite
        client=Mock()
        client.responses.create.return_value.output_text=json.dumps(["a"]*4)
        self.assertFalse(rewrite(self.row,client)["approved"])
        client.responses.create.return_value.output_text="[]"
        with self.assertRaises(ValueError): rewrite(self.row,client)
