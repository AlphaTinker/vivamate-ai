import unittest
from unittest.mock import patch

import main
import test_app


class EvaluationV2Tests(unittest.TestCase):
    setUp = test_app.Checks.setUp

    def test_non_answers(self):
        for answer in [
            "I don't know",
            "I do not know",
            "No idea!",
            "Naku teliyadu",
            "I am not sure",
            "Skip",
        ]:
            with self.subTest(answer=answer):
                self.assertTrue(main.is_non_answer(answer))

    def test_partial_answers_not_rejected(self):
        for answer in [
            "I am not sure but ACK confirms receipt",
            "TCP uses sequence numbers",
            "Operating system manages memory",
        ]:
            with self.subTest(answer=answer):
                self.assertFalse(main.is_non_answer(answer))

    def test_non_answer_zero_without_llm(self):
        with patch("sarvam.ask", return_value=self.quiz) as ask:
            sid = self.c.post("/start").json()["id"]

            response = self.c.post(
                f"/grade/{sid}/0",
                json={"text": "I don't know", "attempt": 1},
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["score"], 0)
            self.assertEqual(ask.call_count, 1)
            self.assertNotIn("english", response.json())

    def test_irrelevant_answer_zero(self):
        bad_grade = dict(
            self.grade,
            correct=0,
            complete=2,
            clear=2,
            terms=1,
        )

        with patch("sarvam.ask", side_effect=[self.quiz, bad_grade]):
            sid = self.c.post("/start").json()["id"]

            response = self.c.post(
                f"/grade/{sid}/0",
                json={"text": "I like cricket", "attempt": 1},
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["score"], 0)

    def test_non_answer_can_retry(self):
        with patch("sarvam.ask", side_effect=[self.quiz, self.grade]):
            sid = self.c.post("/start").json()["id"]

            first = self.c.post(
                f"/grade/{sid}/0",
                json={"text": "No idea", "attempt": 1},
            )

            second = self.c.post(
                f"/grade/{sid}/0",
                json={"text": "ACK confirms receipt", "attempt": 2},
            )

            self.assertEqual(first.json()["score"], 0)
            self.assertEqual(second.status_code, 200)
            self.assertEqual(second.json()["score"], 7)

            report = self.c.get(f"/report/{sid}").json()
            self.assertEqual(report[0]["scores"], [0, 7])


if __name__ == "__main__":
    unittest.main()
