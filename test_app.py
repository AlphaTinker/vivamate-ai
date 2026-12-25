import unittest, tempfile, os
from unittest.mock import patch
from fastapi.testclient import TestClient
import main

class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        main.DB=os.path.join(tmp.name,"test.db")
        self.c=TestClient(main.app)
        self.quiz={"questions":[dict(question="Why send the final ACK?",page=1,
            quote="Each SYN consumes one sequence number.",concepts=["SYN","ACK"])]}
        self.grade=dict(correct=3,complete=1,clear=2,terms=1,evidence="TCP",
                        missing="why",probe="Why?",hint="Think again",english="Example")
    def test_bad_pdf(self):
        self.assertEqual(self.c.post("/start",files={"file":("x.pdf",b"no")}).status_code,422)
    def test_false_quote(self):
        self.quiz["questions"][0]["page"]=7
        with patch("sarvam.ask",return_value=self.quiz):
            self.assertEqual(self.c.post("/start").status_code,502)
    def test_retry_range(self):
        for field, value in dict(correct=5, complete=4, clear=3, terms=2).items():
            for bad in (-1,value):
                with patch("sarvam.ask",side_effect=[dict(self.grade,**{field:bad}),self.grade]) as ask:
                    result=main.assess("grade",{})
                    self.assertEqual(result[field],self.grade[field])
                    self.assertEqual(ask.call_count,2)

    def test_loop(self):
        with patch("sarvam.ask",side_effect=[self.quiz,dict(self.grade,correct=8),dict(self.grade,terms=2),self.grade,self.grade]):
            start=self.c.post("/start").json()
            self.assertNotIn("concepts",str(start))
            sid=start["id"]
            def attempt(n):
                return self.c.post(f"/grade/{sid}/0",json={"text":"TCP answer","attempt":n})
            self.assertEqual(attempt(1).status_code,502)
            self.assertNotIn("english",attempt(1).json())
            self.assertEqual(attempt(1).status_code,409)
            self.assertEqual(attempt(2).json()["score"],7)
            url="/report/"+sid
            self.assertEqual(self.c.get(url).json()[0]["scores"],[7,7])
            self.c.delete("/session/"+sid)
            self.assertEqual(self.c.get(url).status_code,404)
