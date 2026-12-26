import unittest
from unittest.mock import patch
from fastapi import HTTPException
import main


class FeedbackChecks(unittest.TestCase):

    def response(self, **changes):
        result = {
            "correct": 4,
            "complete": 2,
            "clear": 2,
            "terms": 1,
            "missing": "Explain the interface role.",
            "probe": "How are application requests handled?",
            "hint": "Think about communication with hardware.",
            "english": "Example answer."
        }
        result.update(changes)
        return result

    def test_placeholder_detection(self):
        for value in ("None", " none ", "NULL", "N/A", ""):
            with self.subTest(value=value):
                self.assertTrue(main.feedback_is_empty(value))

    def test_meaningful_feedback(self):
        self.assertFalse(
            main.feedback_is_empty("Explain the missing concept.")
        )

    @patch("main.sarvam.ask")
    def test_imperfect_feedback_regenerated(self, ask):
        ask.side_effect = [
            self.response(probe="None", hint="None"),
            self.response()
        ]
        result = main.assess("Evaluate", {})
        self.assertEqual(ask.call_count, 2)
        self.assertNotEqual(result["probe"], "None")

    @patch("main.sarvam.ask")
    def test_persistent_invalid_feedback_rejected(self, ask):
        ask.return_value = self.response(
            missing="None", probe="None", hint="None"
        )
        with self.assertRaises(HTTPException) as ctx:
            main.assess("Evaluate", {})
        self.assertEqual(ctx.exception.status_code, 502)

    @patch("main.sarvam.ask")
    def test_final_attempt_needs_no_followup(self, ask):
        ask.return_value = self.response(
            probe="None", hint="None"
        )
        result = main.assess(
            "Evaluate", {}, require_followup=False
        )
        self.assertEqual(result["complete"], 2)
        self.assertEqual(ask.call_count, 1)

    @patch("main.sarvam.ask")
    def test_final_attempt_missing_fallback(self, ask):
        ask.return_value = self.response(
            missing="None", probe="None", hint="None"
        )
        result = main.assess(
            "Evaluate", {}, require_followup=False
        )
        self.assertEqual(result["correct"], 4)
        self.assertEqual(result["complete"], 2)
        self.assertIn("did not identify", result["missing"])
        self.assertEqual(ask.call_count, 1)

    @patch("main.sarvam.ask")
    def test_final_attempt_omitted_feedback(self, ask):
        raw = self.response()
        for key in ("missing", "probe", "hint"):
            raw.pop(key)

        ask.return_value = raw
        result = main.assess(
            "Evaluate", {}, require_followup=False
        )

        self.assertEqual(result["correct"], 4)
        self.assertEqual(result["complete"], 2)
        self.assertIn("did not identify", result["missing"])
        self.assertEqual(ask.call_count, 1)

    @patch("main.sarvam.ask")
    def test_final_attempt_null_feedback(self, ask):
        ask.return_value = self.response(
            missing=None, probe=None, hint=None
        )

        result = main.assess(
            "Evaluate", {}, require_followup=False
        )

        self.assertIn("did not identify", result["missing"])
        self.assertEqual(ask.call_count, 1)

    @patch("main.sarvam.ask")
    def test_final_attempt_invalid_scores_rejected(self, ask):
        ask.return_value = self.response(
            correct=8, missing=None
        )

        with self.assertRaises(HTTPException) as ctx:
            main.assess(
                "Evaluate", {}, require_followup=False
            )

        self.assertEqual(ctx.exception.status_code, 502)

    @patch("main.sarvam.ask")
    def test_perfect_score_allows_none(self, ask):
        ask.return_value = self.response(
            complete=3,
            missing="None",
            probe="None",
            hint="None"
        )
        result = main.assess("Evaluate", {})
        self.assertEqual(result["complete"], 3)
        self.assertEqual(ask.call_count, 1)


if __name__ == "__main__":
    unittest.main()
