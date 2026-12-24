import unittest
from unittest.mock import patch
import tempfile, json, os
from pathlib import Path
import studio

def sample(**changes):
    q=dict(id="one",account="gym",date="2026-12-25",title="Test",video_url="https://cdn.example.net/video.mp4",caption="Sample",approved=True,sources=["https://www.cdc.gov"],licensed_media=True)
    q.update(changes);return q
class Fake:
    def __init__(self,slot): self.slot=slot
    def verify(self): return "gymgyaan.in"
    def create(self,q): return "123"
    def wait(self,cid): pass
    def publish(self,cid): return "456"
class TestStudio(unittest.TestCase):
    def test_pick_approved(self):
        self.assertEqual(studio.pick([sample()],"gym","2026-12-25",{})["id"],"one")
    def test_unapproved(self):
        self.assertIsNone(studio.pick([sample(approved=False)],"gym","2026-12-25",{}))
    def test_duplicate_slot(self):
        with self.assertRaises(studio.StudioError): studio.validate_queue([sample(),sample(id="two")])
    def test_duplicate_ledger(self):
        self.assertIsNone(studio.pick([sample()],"gym","2026-12-25",{"gym:2026-12-25":{"content_id":"one","status":"review_required"}}))
    def test_invalid_url(self):
        with self.assertRaises(studio.StudioError): studio.validate_queue([sample(video_url="http://bad.com/v.mp4")])
    def test_unlicensed_video(self):
        with self.assertRaises(studio.StudioError): studio.validate_queue([sample(licensed_media=False)])
    def test_success_and_no_second_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue=Path(tmp)/"queue.json";state=Path(tmp)/"state.json"
            queue.write_text(json.dumps([sample()]));state.write_text("{}")
            with patch.object(studio,"QUEUE",queue),patch.object(studio,"STATE",state),patch.dict(os.environ,{"ENABLE_LIVE_PUBLISHING":"true"}):
                studio.run("gym","2026-12-25",True,False,Fake)
                self.assertEqual(json.loads(state.read_text())["gym:2026-12-25"]["media_id"],"456")
                studio.run("gym","2026-12-25",True,False,lambda _: self.fail("must not repost"))
    def test_ambiguous_publish_is_held(self):
        class Bad(Fake):
            def publish(self,cid): raise studio.StudioError("uncertain")
        with tempfile.TemporaryDirectory() as tmp:
            q=Path(tmp)/"q.json";s=Path(tmp)/"s.json"
            q.write_text(json.dumps([sample()]));s.write_text("{}")
            with patch.object(studio,"QUEUE",q),patch.object(studio,"STATE",s),patch.dict(os.environ,{"ENABLE_LIVE_PUBLISHING":"true"}):
                with self.assertRaises(studio.StudioError): studio.run("gym","2026-12-25",True,False,Bad)
                self.assertEqual(json.loads(s.read_text())["gym:2026-12-25"]["status"],"review_required")
    def test_dry_run_never_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            q=Path(tmp)/"q.json";s=Path(tmp)/"s.json"
            q.write_text(json.dumps([sample()]));s.write_text("{}")
            with patch.object(studio,"QUEUE",q),patch.object(studio,"STATE",s):
                studio.run("gym","2026-12-25",False,False,lambda _:self.fail("network called"))
                self.assertEqual(s.read_text(),"{}")
    def test_unified_default_api_and_identity(self):
        with patch.dict(os.environ,{"GYM_IG_TOKEN":"test-token","GYM_IG_USER_ID":"123","IG_API_VERSION":""}):
            client=studio.Instagram("gym")
            self.assertEqual(client.base,"https://graph.facebook.com/v27.0")
            with patch.object(client,"request",return_value={"id":"123","username":"gymgyaan.in"}) as req:
                self.assertEqual(client.verify(),"gymgyaan.in")
                req.assert_called_once_with("GET","123",{"fields":"id,username"})
    def test_unified_token_wrong_account_refused(self):
        with patch.dict(os.environ,{"BODY_IG_TOKEN":"test-token","BODY_IG_USER_ID":"456","IG_API_VERSION":"v27.0"}):
            client=studio.Instagram("body")
            with patch.object(client,"request",return_value={"id":"123","username":"gymgyaan.in"}):
                with self.assertRaises(studio.StudioError): client.verify()
class TokenFormatting(unittest.TestCase):
    def test_body_trailing_newline(self):
        with patch.dict(os.environ, {"BODY_IG_TOKEN":" sample\r\n","BODY_IG_USER_ID":"456"}):
            self.assertEqual(studio.Instagram("body").token, "sample")

    def test_embedded_newline_rejected(self):
        with patch.dict(os.environ, {"BODY_IG_TOKEN":"sample\nvalue","BODY_IG_USER_ID":"456"}):
            with self.assertRaisesRegex(studio.StudioError, "token formatting"):
                studio.Instagram("body")

if __name__=="__main__":unittest.main()
