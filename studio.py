"""A safety-first publisher for approved DecodeVerse Reels, Python 3.11+."""
from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue.json"
STATE = ROOT / "state.json"
IST = ZoneInfo("Asia/Kolkata")
ACCOUNTS = {
    "gym": {"username": "gymgyaan.in", "prefix": "GYM", "hour": 7},
    "body": {"username": "bodydecode.hindi", "prefix": "BODY", "hour": 19},
}
class StudioError(Exception):
    pass

def read_json(path):
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)

def validate_queue(items):
    seen_ids, seen_slots = set(), set()
    for q in items:
        required = {"id", "account", "date", "title", "video_url", "caption", "approved", "sources", "licensed_media"}
        if not required.issubset(q):
            raise StudioError("Queue item has missing fields")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", q["id"]):
            raise StudioError("Invalid content id")
        date = dt.date.fromisoformat(q["date"])
        slot = (q["account"], date)
        if q["account"] not in ACCOUNTS or q["id"] in seen_ids or slot in seen_slots:
            raise StudioError("Duplicate content ID/date-account or unknown account")
        seen_ids.add(q["id"])
        seen_slots.add(slot)
        if q["approved"] is True:
            if q.get("scenes"):
                if q["video_url"] or len(q["scenes"]) != 4:
                    raise StudioError("Expected four scenes and no external URL")
            else:
                u = urllib.parse.urlsplit(q["video_url"])
                if u.scheme != "https" or not u.hostname or u.username or u.password:
                    raise StudioError("Approved video needs accessible HTTPS URL without credentials")
                if u.hostname in {"example.com", "example.org", "localhost"} or u.hostname.endswith(".example"):
                    raise StudioError("Placeholder URL cannot be approved")
            if q["licensed_media"] is not True or not q["sources"] or not all(str(s).startswith("https://") for s in q["sources"]):
                raise StudioError("Approved post must have fact-check sources and verified media rights")
            if not q["caption"].strip() or len(q["caption"]) > 2200:
                raise StudioError("Caption must be 1–2200 characters")
    return items

def pick(items, slot, date, state):
    q = next((q for q in items if q["account"] == slot and q["date"] == date), None)
    if not q or q["approved"] is not True:
        return None
    if f"{slot}:{date}" in state or any(v.get("content_id") == q["id"] for v in state.values()):
        return None
    return q

def save_state(state, persist=False):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    tmp.replace(STATE)
    if persist:
        # Fail closed before API calls if a durable state write is not confirmed.
        for args in (["git","add","--","state.json"],
                     ["git","-c","user.name=DecodeVerse Bot","-c","user.email=decodeverse-bot@users.noreply.github.com","commit","-m","Update publishing ledger"],
                     ["git","push"]):
            r = subprocess.run(args, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode:
                raise StudioError("Ledger persistence failed; stop and reconcile manually")

class Instagram:
    def __init__(self, slot):
        cfg = ACCOUNTS[slot]
        self.expected = cfg["username"]
        self.token = os.environ.get(cfg["prefix"]+"_IG_TOKEN", "").strip()
        if not self.token.isascii() or not self.token.isprintable() or " " in self.token:
            raise StudioError(f"Invalid {slot} token formatting. Replace the token with a single line.")
        self.uid = os.environ.get(cfg["prefix"]+"_IG_USER_ID", "")
        self.version = os.environ.get("IG_API_VERSION") or "v27.0"
        if not self.token or not re.fullmatch(r"\d+", self.uid) or not re.fullmatch(r"v\d+\.\d+", self.version):
            raise StudioError(f"Missing API version, token or user ID for {slot}")
        self.base = "https://graph.facebook.com/"+self.version
    def request(self, method, path, data=None):
        data = data or {}
        # Authorization in header; never log full requests, exception URLs, or returned tokens.
        url = self.base + "/" + path
        payload = None
        if method == "GET":
            if data: url += "?" + urllib.parse.urlencode(data)
        else:
            payload = urllib.parse.urlencode(data).encode()
        request = urllib.request.Request(url, data=payload, method=method,
             headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                result = json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                error = json.loads(exc.read()).get("error", {})
                code = error.get("code", "unknown")
                subcode = error.get("error_subcode", "unknown")
            except Exception:
                code = subcode = "unknown"
            raise StudioError(f"Meta rejected request (HTTP {exc.code}; code {code}; subcode {subcode})") from None
        except json.JSONDecodeError:
            raise StudioError("Invalid JSON from Meta. Check account status before retrying.") from None
        except (urllib.error.URLError, TimeoutError):
            raise StudioError("Meta connection failed. Check account status before retrying.") from None
        except ValueError:
            raise StudioError("Meta request failed or returned an uncertain response; do not retry publication blindly") from None
        if "error" in result:
            raise StudioError("Meta returned API error")
        return result
    def verify(self):
        result = self.request("GET", self.uid, {"fields":"id,username"})
        if result.get("username","").casefold() != self.expected.casefold() or str(result.get("id")) != self.uid:
            raise StudioError("Token/account mismatch: refusing publication")
        return self.expected
    def create(self, q):
        data = {"media_type":"REELS", "caption":q["caption"], "share_to_feed":"true"}
        if q.get("scenes"):
            import tempfile
            from reels import render
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"reel.mp4"
                render(q,path)
                video = path.read_bytes()
            data["upload_type"] = "resumable"
        else:
            data["video_url"] = q["video_url"]
        result = self.request("POST", self.uid+"/media", data)
        cid = str(result.get("id") or "")
        if not re.fullmatch("[0-9]+", cid):
            raise StudioError("Media container creation was not confirmed")
        if q.get("scenes"):
            import http.client
            conn = http.client.HTTPSConnection("rupload.facebook.com", timeout=120)
            try:
                conn.request("POST", f"/ig-api-upload/{self.version}/{cid}", video,
                             {"Authorization":"OAuth "+self.token, "offset":"0",
                              "file_size":str(len(video)), "Content-Type":"application/octet-stream"})
                response = conn.getresponse()
                if response.status != 200 or json.load(response).get("success") is not True:
                    raise StudioError("Direct upload rejected. Review the container before retrying.")
            except (OSError, http.client.HTTPException, ValueError, AttributeError):
                raise StudioError("Upload uncertain. Review before retrying.") from None
            finally:
                conn.close()
        return cid
    def wait(self, cid, attempts=10, interval=60):
        for n in range(attempts):
            code = self.request("GET", cid, {"fields":"status_code"}).get("status_code")
            if code == "FINISHED": return
            if code in {"ERROR","EXPIRED","PUBLISHED"}:
                raise StudioError(f"Container status {code}; review before any further action")
            if n+1<attempts: time.sleep(interval)
        raise StudioError("Container was not ready before timeout")
    def publish(self, cid):
        result = self.request("POST", self.uid+"/media_publish", {"creation_id":cid})
        if not result.get("id"):
            raise StudioError("Publish response uncertain; reconcile with Instagram")
        return str(result["id"])

def run(slot, date, live=False, persist=False, client_factory=Instagram):
    items = validate_queue(read_json(QUEUE))
    state = read_json(STATE)
    q = pick(items, slot, date, state)
    if not q:
        print(f"{slot} {date}: no new approved reel; no publication")
        return
    print(f"{slot} {date}: {q['id']} — {q['title']}")
    if not live:
        print("DRY RUN — no external requests")
        return
    if os.environ.get("ENABLE_LIVE_PUBLISHING") != "true":
        raise StudioError("Live publishing disabled")
    client = client_factory(slot)
    print("Verified account:",client.verify())
    key = f"{slot}:{date}"
    record = {"content_id":q["id"],"status":"claimed","updated_at":dt.datetime.now(dt.timezone.utc).isoformat()}
    state[key] = record
    save_state(state,persist)
    try:
        cid = client.create(q)
        record.update(status="container_created",container_id=cid)
        save_state(state,persist)
        client.wait(cid)
        record["status"]="publishing"
        save_state(state,persist)
        media_id = client.publish(cid)
        record.update(status="published",media_id=media_id)
        save_state(state,persist)
    except Exception:
        record["status"] = "review_required"
        save_state(state,persist)
        raise
    print("Published Reel ID:", media_id)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("preview","check","publish","schedule"))
    p.add_argument("--account", choices=ACCOUNTS, required=False)
    p.add_argument("--date", help="YYYY-MM-DD for local testing only")
    p.add_argument("--persist", action="store_true",help="Persist ledger changes in private repo with git push")
    a=p.parse_args()
    now=dt.datetime.now(IST)
    date=a.date or now.date().isoformat()
    try:
        dt.date.fromisoformat(date)
        if a.mode=="schedule":
            # Allow modest Actions delays without posting yesterday's queue.
            # A delayed run outside the 2-hour window intentionally skips.
            eligible=[k for k,v in ACCOUNTS.items() if v["hour"]<=now.hour<v["hour"]+2]
            if not eligible:
                print("Outside publishing window; no action");return
            slot=eligible[0]
        else:
            if not a.account: p.error("--account required for this mode")
            slot=a.account
        if a.mode=="check":
            print("Verified account:", Instagram(slot).verify());return
        if a.mode in {"schedule","publish"} and date!=now.date().isoformat():
            raise StudioError("Only current IST date may be published")
        live=a.mode=="publish" or (a.mode=="schedule" and os.environ.get("ENABLE_LIVE_PUBLISHING")=="true")
        if live and os.environ.get("GITHUB_ACTIONS")=="true" and not a.persist:
            raise StudioError("Live scheduled runs require durable ledger")
        run(slot,date,live,a.persist)
    except (StudioError,ValueError,KeyError,TypeError) as exc:
        print("STOP:",str(exc));raise SystemExit(1)
if __name__=="__main__":
    main()

