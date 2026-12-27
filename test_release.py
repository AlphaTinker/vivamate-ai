import os
import unittest
from unittest.mock import patch

import main
import test_app


class ReleaseTests(unittest.TestCase):
    setUp = test_app.Checks.setUp

    @patch.dict(os.environ, REQUIRE_INVITE="1", DEMO_INVITE="", PUBLIC_DEMO="1")
    @patch("sarvam.ask")
    def test_invited_demo(self, ask):
        self.assertFalse(self.c.get("/status").json()["configured"])
        self.assertEqual(self.c.post("/start").status_code, 503)
        self.assertEqual(self.c.post("/start", data={"mode":"offline"}).status_code, 200)
        code = "x" * 32
        os.environ["DEMO_INVITE"] = code
        self.assertNotIn(code, self.c.get("/status").text)
        self.assertEqual(self.c.post("/start").status_code, 403)
        self.assertEqual(self.c.post("/start", headers={"X-Invite":"wrong"}).status_code, 403)
        ask.assert_not_called()
        ask.return_value = self.quiz
        sid = self.c.post("/start", headers={"X-Invite":code}).json()["id"]
        self.assertEqual(self.c.get(f"/speak/{sid}/0").status_code, 403)
        self.assertEqual(self.c.post("/listen", files={"file":("a.wav",b"a")}).status_code, 403)
        self.assertEqual(self.c.post(f"/grade/{sid}/0", json={"text":"TCP","attempt":1}).status_code, 403)
        self.assertEqual(self.c.delete(f"/session/{sid}").status_code, 200)
        self.assertEqual(ask.call_count, 1)

    @patch("sarvam.ask")
    def test_feedback_and_repetition(self, ask):
        partial = dict(self.grade, strength="TCP confirms", localized="ఉదాహరణ")
        ask.side_effect = [self.quiz, partial, dict(partial, correct=4, complete=3)]
        sid = self.c.post("/start", data={"language":"te-IN"}).json()["id"]
        url = f"/grade/{sid}/0"
        first = self.c.post(url, json={"text":"TCP confirms " * 4,"attempt":1}).json()
        self.assertEqual(first["score"], 7)
        self.assertEqual(first["strength"], "TCP confirms")
        self.assertNotIn("localized", first)
        self.assertIn("Repetition must never increase", ask.call_args.args[0])
        final = self.c.post(url, json={"text":"ACK acknowledges the SYN","attempt":2}).json()
        self.assertEqual(final["score"], 10)
        self.assertNotIn("strength", final)
        self.assertEqual(final["localized"], partial["localized"])
        self.assertEqual(final["english"], partial["english"])

    @patch("sarvam.ask")
    def test_leak_rejected_and_wrong_answer_not_praised(self, ask):
        leak = dict(self.grade, hint="Example answer", english="Example answer.")
        ask.side_effect = [self.quiz, leak, leak, dict(self.grade, correct=0, strength="tea")]
        sid = self.c.post("/start").json()["id"]
        url = f"/grade/{sid}/0"
        data = {"text":"It makes tea","attempt":1}
        self.assertEqual(self.c.post(url, json=data).status_code, 502)
        result = self.c.post(url, json=data).json()
        self.assertEqual(result["score"], 0)
        self.assertNotIn("strength", result)
