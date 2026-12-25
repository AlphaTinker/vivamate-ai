import unittest
from unittest.mock import patch
import test_app,main

class Generation(unittest.TestCase):
    setUp=test_app.Checks.setUp
    def test_repair_missing_fields(self):
        with patch("sarvam.ask",side_effect=[{"questions":[{"page":1}]},self.quiz]) as ask:
            self.assertEqual(self.c.post("/start").status_code,200)
            self.assertEqual(ask.call_count,2)
            self.assertEqual(ask.call_args_list[0].kwargs["schema"],main.QUIZ_SCHEMA)
    def test_diagnostic(self):
        with patch("sarvam.ask",return_value={"questions":[{"page":1}]}) as ask:
            r=self.c.post("/start")
            self.assertEqual(r.status_code,502)
            self.assertIn("questions.0.question",r.text)
            self.assertEqual(ask.call_count,2)
    def test_single(self):
        with patch("sarvam.ask",return_value=self.quiz["questions"][0]):
            self.assertEqual(self.c.post("/start").status_code,200)
    def test_five(self):
        qs=[dict(self.quiz["questions"][0],question=f"Explain concept {n}?") for n in range(5)]
        with patch("sarvam.ask",side_effect=[qs[:1],qs]):
            self.assertEqual(len(self.c.post("/start",data={"count":5}).json()["questions"]),5)
    def test_repeated(self):
        with patch("sarvam.ask",return_value=self.quiz["questions"]*3):
            self.assertEqual(self.c.post("/start",data={"count":3}).status_code,502)
    def test_schema_fallback(self):
        with patch("sarvam.ask",side_effect=[main.HTTPException(502,"Sarvam returned 400 on chat"),self.quiz]):
            self.assertEqual(self.c.post("/start").status_code,200)
    def test_perfect(self):
        perfect=dict(self.grade,correct=4,complete=3,clear=2,terms=1,probe="Why this order?")
        with patch("sarvam.ask",side_effect=[self.quiz,perfect]):
            sid=self.c.post("/start").json()["id"]
            answer={"text":"text, data, heap, stack","attempt":1}
            result=self.c.post(f"/grade/{sid}/0",json=answer).json()
            self.assertEqual(result["score"],10)
            self.assertEqual(result["probe"],"")
            self.assertIn("quote",result)
            self.assertEqual(self.c.get("/report/"+sid).json()[0]["scores"],[10])
            answer["attempt"]=2
            self.assertEqual(self.c.post(f"/grade/{sid}/0",json=answer).status_code,409)
