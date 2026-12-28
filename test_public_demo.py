"""Public-mode loopback checks. Only the outbound Sarvam transport is mocked."""
import base64
from collections import deque
from contextlib import closing
import io
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import wave

import httpx
import uvicorn

import main
import usage_guard as guard


def recording():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(bytes(16000))
    return stream.getvalue()


class PublicSmoke(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(main, "DB", os.path.join(tmp, "demo.db")))
        self.enterContext(patch.dict(os.environ, PUBLIC_DEMO="1",
                                     SARVAM_API_KEY="test-placeholder",
                                     API_DAILY_LIMIT="7", API_MINUTE_LIMIT="15",
                                     API_CONCURRENT_LIMIT="3"))
        self.enterContext(patch.multiple(guard, _used=0, _active=0, _day=None, _recent=deque()))
        self.post = self.enterContext(patch("sarvam.httpx.post", side_effect=self.provider))
        self.models = []
        self.quiz = {"questions": [dict(question="Why send the final ACK?", page=1,
                     quote="Each SYN consumes one sequence number.", concepts=["SYN", "ACK"])]}
        grade = dict(correct=3, complete=1, clear=2, terms=1, missing="Sequence number",
                     probe="What does the ACK acknowledge?", hint="Consider the SYN.",
                     english="The ACK confirms receipt of the server SYN.")
        self.replies = iter([{}, self.quiz, dict(grade, correct=9), grade, grade])

    def provider(self, url, **kwargs):
        self.assertEqual(guard._active, 1)
        self.assertEqual(guard._used, len(self.models) + 1)
        payload = kwargs.get("json") or kwargs["data"]
        self.models.append(payload["model"])
        if url.endswith("/speech-to-text"):
            reply = {"transcript": "TCP confirms the reply"}
        elif url.endswith("/text-to-speech"):
            self.assertEqual(payload["language_code"], "te-IN")
            reply = {"audios": [base64.b64encode(recording()).decode()]}
        else:
            self.assertTrue(url.endswith("/v1/chat/completions"))
            reply = {"choices": [{"message": {"content": json.dumps(next(self.replies))}}]}
        return httpx.Response(200, request=httpx.Request("POST", url), json=reply)

    def test_public_loopback(self):
        sock = self.enterContext(socket.socket())
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(
            main.app, proxy_headers=False, access_log=False, limit_concurrency=12,
            log_config=None, log_level="error", ws="none"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        def stop():
            server.should_exit = True
            thread.join(5)
            self.assertFalse(thread.is_alive())
        self.addCleanup(stop)
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(server.started)
        c = self.enterContext(httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False))
        self.assertEqual(c.get("/").status_code, 200)
        self.assertTrue(c.get("/status").json()["configured"])
        self.assertEqual(c.get("/status").json()["version"], "2.4.1")
        self.assertTrue(c.post("/start", data={"mode": "offline"}).json()["cards"])
        self.post.assert_not_called()
        sid = c.post("/start", data={"language": "te-IN"}).json()["id"]
        self.assertEqual(c.get(f"/speak/{sid}/0").content, recording())
        text = c.post("/listen", files={"file": ("demo.wav", recording())}).json()["text"]
        first = c.post(f"/grade/{sid}/0", json=dict(text=text, attempt=1)).json()
        self.assertNotIn("english", first)
        self.assertTrue(first["probe"])
        final = c.post(f"/grade/{sid}/0", json=dict(text="TCP acknowledges the SYN", attempt=2))
        self.assertIn("quote", final.json())
        report = c.get("/report/" + sid)
        self.assertEqual(report.headers["cache-control"], "no-store")
        self.assertEqual(report.json()[0]["scores"], [7, 7])
        self.assertEqual(self.models, ["sarvam-105b"]*2 + ["bulbul:v3", "saaras:v4"] + ["sarvam-105b"]*3)
        self.assertEqual(c.get(f"/speak/{sid}/0").status_code, 429)
        self.assertEqual(self.post.call_count, 7)
        self.assertEqual(guard._active, 0)
        self.assertEqual(c.delete("/session/" + sid).status_code, 200)
        self.assertEqual(c.get("/report/" + sid).status_code, 404)

    def test_quota_blocks_retry(self):
        with patch.dict(os.environ, API_DAILY_LIMIT="1"):
            with self.assertRaises(main.HTTPException) as error:
                main.start(count=1, file=None, mode="sarvam", language="en-IN")
            self.assertEqual(error.exception.status_code, 429)
            self.assertEqual(self.post.call_count, 1)

    def test_expiry_preserves_local_rows(self):
        with patch("sarvam.ask", return_value=self.quiz):
            sid = main.start(count=1, file=None, mode="sarvam", language="en-IN")["id"]
        with closing(main.database()) as db, db:
            db.execute("UPDATE demo_expiry SET expires=0")
            db.execute("INSERT INTO sessions VALUES('local','[]',0)")
        for key in (sid, "local"):
            with self.assertRaises(main.HTTPException) as error:
                main.read(key)
            self.assertEqual(error.exception.status_code, 404)
        main.forget("local")
        with closing(main.database()) as db:
            self.assertEqual(db.execute("SELECT id FROM sessions").fetchall(), [("local",)])
            self.assertEqual(db.execute("SELECT count(*) FROM demo_expiry").fetchone(), (0,))
