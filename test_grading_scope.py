"""Regression fixtures for multilingual retries. All provider calls are mocked."""
import unittest
from unittest.mock import patch

import main
import test_app
from test_day1 import pdf

QUESTION = "TCP త్రీ-వే హ్యాండ్‌షేక్ సమయంలో సర్వర్ పంపే SYN-ACK లో అక్నాలెడ్జ్‌మెంట్ నంబర్ విలువ ఎలా నిర్ణయించబడుతుంది?"
FIRST = "Client పంపిన SYN packet యొక్క sequence number ఆధారంగా server acknowledgement number నిర్ణయిస్తుంది."
SECOND = "Client పంపిన initial sequence number X అయితే, server పంపే SYN ACK packet-లో acknowledgement number X + 1 అవుతుంది. ఎందుకంటే SYN యొక్క sequence number-ను consume చేస్తుంది."
SUPPORT = "The server sends SYN-ACK with sequence number y and acknowledgement x+1."
OTHER = "The client returns ACK with acknowledgement y+1."
PASSAGE = ("The client sends SYN with initial sequence number x. " + SUPPORT + " " +
           OTHER + " Each SYN consumes one sequence number.")
QUIZ = dict(question=QUESTION, source_id=1, support=SUPPORT,
            concepts=["Acknowledge the client with x+1", "SYN consumes one sequence number"])
PARTIAL = dict(correct=2, complete=1, clear=1, terms=1, probe="How is it computed?",
               missing="Explain the calculation", hint="Check the rule",
               english="The server acknowledges x+1 because SYN consumes one sequence number.")
FULL = dict(PARTIAL, correct=4, complete=3, clear=2, missing="None")
WRONG_LOCALE = "సర్వర్ sequence number y అయితే క్లయింట్ చివరి ACK y+1 పంపుతుంది."


class Scope(unittest.TestCase):
    setUp = test_app.Checks.setUp

    def start(self):
        result = self.c.post("/start", data={"language":"te-IN"},
                             files={"file":("TCP_Connection_Notes.pdf", pdf(PASSAGE))})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()["id"]

    def submit(self, sid, n, text):
        return self.c.post(f"/grade/{sid}/0", json=dict(text=text, attempt=n))

    def test_reported_retry(self):
        for extra in [{}, {"improvement":None}, {"improvement":"None"},
                      {"improvement":"x+1"}, {"improvement":"‘X＋１’"},
                      {"improvement":"the client's initial sequence number plus one"}]:
            with self.subTest(extra=extra), patch("sarvam.ask", side_effect=[
                QUIZ, PARTIAL, dict(FULL, localized=WRONG_LOCALE, **extra)
            ]) as ask:
                sid = self.start()
                first = self.submit(sid, 1, FIRST).json()
                self.assertEqual(first["score"], 5)
                self.assertNotIn("english", first)
                second = self.submit(sid, 2, SECOND).json()
                self.assertEqual(second["score"], 10)
                self.assertNotIn("localized", second)
                self.assertIn("x+1", second["english"])
                self.assertEqual((second["filename"], second["page"]), ("TCP_Connection_Notes.pdf", 1))
                self.assertEqual(self.c.get("/report/"+sid).json()[0]["scores"], [5,10])
                self.assertEqual(ask.call_count, 3)

    def test_flat_grade_with_mismatched_example_is_reassessed(self):
        wrong = dict(PARTIAL, localized=WRONG_LOCALE)
        with patch("sarvam.ask", side_effect=[QUIZ, PARTIAL, wrong, FULL]) as ask:
            sid = self.start()
            self.submit(sid, 1, FIRST)
            final = self.submit(sid, 2, SECOND).json()
            self.assertEqual(final["score"], 10)
            self.assertEqual(ask.call_count, 4)

    def test_identical_and_paraphrased(self):
        with patch("sarvam.ask", side_effect=[QUIZ, PARTIAL]) as ask:
            sid = self.start()
            self.submit(sid, 1, FIRST)
            self.assertEqual(self.submit(sid, 2, FIRST).json()["score"], 5)
            self.assertEqual(ask.call_count, 2)
        with patch("sarvam.ask", side_effect=[QUIZ, PARTIAL, dict(FULL, improvement="None")]):
            sid = self.start()
            self.submit(sid, 1, FIRST)
            self.assertEqual(self.submit(sid, 2, "Server uses client SYN sequence number.").json()["score"], 5)

    def test_wrong_formula_is_not_evidence_of_correctness(self):
        for wrong in ("X - 1", "Y + 1", "X + 2"):
            with self.subTest(wrong=wrong), patch("sarvam.ask", side_effect=[
                QUIZ, PARTIAL, dict(FULL, improvement=wrong), PARTIAL
            ]) as ask:
                sid = self.start()
                self.submit(sid, 1, FIRST)
                self.assertEqual(self.submit(sid, 2, SECOND.replace("X + 1", wrong)).json()["score"], 5)
                self.assertEqual(ask.call_count, 4)

    def test_correction_and_aligned_translation(self):
        translated = "సర్వర్ SYN-ACK లో X + ౧ పంపుతుంది."
        with patch("sarvam.ask", side_effect=[QUIZ, PARTIAL, dict(FULL, localized=translated)]):
            sid = self.start()
            self.submit(sid, 1, SECOND.replace("X + 1", "X - 1"))
            result = self.submit(sid, 2, SECOND).json()
            self.assertEqual(result["score"], 10)
            self.assertEqual(result["localized"], translated)

    def test_bad_english_repaired_or_unsaved(self):
        bad = dict(PARTIAL, english=OTHER, localized=WRONG_LOCALE)
        with patch("sarvam.ask", side_effect=[QUIZ, bad, bad, bad, PARTIAL]):
            sid = self.start()
            self.assertEqual(self.submit(sid, 1, FIRST).status_code, 502)
            self.assertEqual(self.c.get("/report/"+sid).json()[0]["scores"], [])
            self.assertEqual(self.submit(sid, 1, FIRST).json()["score"], 5)

    def test_unsupported_scope_regenerates(self):
        for change in [dict(support="This is fabricated."), dict(support=OTHER),
                       dict(concepts=["client sends y+1", "client sends final ACK"]),
                       dict(concepts=["x+2", "extra increment"])]:
            with self.subTest(change=change), patch("sarvam.ask", side_effect=[dict(QUIZ, **change), QUIZ]) as ask:
                sid = self.start()
                self.assertEqual(ask.call_count, 2)
                self.assertEqual(main.read(sid)[0][0]["support"], SUPPORT)

    def test_unrelated_mixed_language_gain(self):
        quiz = dict(question="What does flow control protect?", source_id=1,
                    concepts=["receiver", "available buffer space"])
        with patch("sarvam.ask", side_effect=[quiz, dict(PARTIAL, english="Protect the receiver."),
                  dict(FULL, english="Protect the receiver using available buffer space.", improvement="None")]):
            sid = self.c.post("/start", data={"language":"te-IN"},
                              files={"file":("flow.txt", b"Flow control protects the receiver. The receiver advertises the available buffer space.")}).json()["id"]
            self.submit(sid, 1, "receiver ని protect చేస్తుంది")
            result = self.submit(sid, 2, "receiver ని protect చేస్తుంది, available buffer space advertise చేస్తుంది").json()
            self.assertEqual(result["score"], 10)

    def test_unrelated_formula_with_missing_evidence(self):
        quiz = dict(question="How is the next counter calculated?", source_id=1,
                    support="The next counter is n + 4.", concepts=["n + 4", "stride of four"])
        files = {"file": ("counter.txt", b"The next counter is n + 4. Each operation advances four slots in the circular sequence.")}
        partial = dict(PARTIAL, english="The next counter is n + 4.")
        with patch("sarvam.ask", side_effect=[quiz, partial, dict(FULL, english=partial["english"])]):
            sid = self.c.post("/start", files=files).json()["id"]
            self.submit(sid, 1, "The next counter is n - 4.")
            result = self.submit(sid, 2, "The next counter is n+4.").json()
            self.assertEqual(result["score"], 10)

    def test_source_language_independent_extension(self):
        quiz = dict(question="How does flow control work?", source_id=1,
                    concepts=["receiver", "available buffer space"])
        with patch("sarvam.ask", side_effect=[quiz, dict(PARTIAL, english="Protect the receiver."),
                  dict(FULL, english="The receiver advertises its available buffer space.")]):
            sid = self.c.post("/start", data={"language":"te-IN"},
                              files={"file":("flow.txt", b"Flow control protects the receiver. The receiver advertises the available buffer space.")}).json()["id"]
            self.submit(sid, 1, "receiver ని కాపాడుతుంది")
            final = self.submit(sid, 2, "receiver ని కాపాడుతుంది. ఖాళీగా ఉన్న స్థలాన్ని పంపేవారికి తెలియజేస్తుంది.")
            self.assertEqual(final.json()["score"], 10)
