import unittest
from unittest.mock import patch

import main
import test_app


class RetryReliabilityTests(unittest.TestCase):
    setUp = test_app.Checks.setUp

    def test_identical_retry_reuses_grade_without_provider_call(self):
        answer = "TCP confirms receipt " + "and explains the connection " * 12
        with patch("sarvam.ask", side_effect=[self.quiz, self.grade]) as ask:
            sid = self.c.post("/start").json()["id"]
            url = f"/grade/{sid}/0"
            first = self.c.post(url, json={"text": answer, "attempt": 1})
            second = self.c.post(url, json={"text": " " + answer + " ", "attempt": 2})
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(second.status_code, 200, second.text)
            self.assertEqual(first.json()["score"], second.json()["score"])
            for key in ("correct", "complete", "clear", "terms"):
                self.assertEqual(first.json()[key], second.json()[key])
            self.assertEqual(ask.call_count, 2)
            self.assertNotIn("answer_digest", first.json())
            self.assertNotIn("answer_digest", second.json())
            self.assertNotIn("english", first.json())
            self.assertIn("english", second.json())
            self.assertIn("quote", second.json())

    def test_changed_answer_after_excerpt_is_evaluated(self):
        prefix = "TCP confirms receipt " + "and explains the connection " * 12
        revised = prefix + " Each SYN consumes one sequence number."
        full = dict(self.grade, correct=4, complete=3)
        with patch("sarvam.ask", side_effect=[self.quiz, self.grade, full]) as ask:
            sid = self.c.post("/start").json()["id"]
            url = f"/grade/{sid}/0"
            first = self.c.post(url, json={"text": prefix, "attempt": 1})
            second = self.c.post(url, json={"text": revised, "attempt": 2})
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(second.status_code, 200, second.text)
            self.assertEqual(second.json()["score"], 10)
            self.assertEqual(ask.call_count, 3)
            data = ask.call_args.args[1]
            self.assertEqual(data["answer"], revised)
            self.assertEqual(data["prior_attempt"]["excerpt"], prefix[:200])
            self.assertEqual(data["prior_attempt"]["rubric"]["correct"], 3)
            self.assertNotIn("answer_digest", str(data))

    def test_changed_answer_can_score_lower(self):
        weak = dict(self.grade, correct=1, complete=0, clear=1, terms=0)
        with patch("sarvam.ask", side_effect=[self.quiz, self.grade, weak]):
            sid = self.c.post("/start").json()["id"]
            url = f"/grade/{sid}/0"
            first = self.c.post(url, json={"text": "ACK confirms receipt", "attempt": 1})
            second = self.c.post(url, json={"text": "TCP is a protocol", "attempt": 2})
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(second.status_code, 200, second.text)
            self.assertEqual(second.json()["score"], 2)

    def test_hint_containing_full_model_answer_is_repaired(self):
        leaked = dict(self.grade, hint="Example")
        with patch("sarvam.ask", side_effect=[leaked, self.grade]) as ask:
            result = main.assess("Evaluate", {})
            self.assertEqual(result["hint"], self.grade["hint"])
            self.assertEqual(ask.call_count, 2)


if __name__ == "__main__":
    unittest.main()
