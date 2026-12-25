import unittest
from unittest.mock import patch
import main,test_app
from test_day1 import pdf

class Sources(unittest.TestCase):

    def setUp(self):
        test_app.Checks.setUp(self)
        self.row=dict(question="What does a PCB store?",source_id=1,concepts=["state","registers"])
        self.text="A PCB stores the process state and register values. It also tracks scheduling information."

    def test_19_pages(self):
        file=pdf(*([""]*18+[self.text]))
        with patch("sarvam.ask",return_value={"questions":[self.row]}) as ask:
            r=self.c.post("/start",files={"file":("os.pdf",file)})
            self.assertEqual(r.status_code,200)
            self.assertEqual(ask.call_count,1)
            self.assertNotIn(self.text,r.text)
            qs,_=main.read(r.json()["id"])
            self.assertEqual(qs[0]["page"],19)
            self.assertEqual(qs[0]["quote"],self.text)

    def test_model_cant_rewrite_quote(self):
        with patch("sarvam.ask",return_value=dict(self.row,page=99,quote="A paraphrase")):
            q=main.generate({7:self.text},1,False)[0]
            self.assertEqual((q["page"],q["quote"]),(7,self.text))

    def test_unknown_id(self):
        for key in [True,0,99,None,[],1.1]:
            with patch("sarvam.ask",return_value=dict(self.row,source_id=key)):
                self.assertEqual(self.c.post("/start").status_code,502)

    def test_retry(self):
        with patch("sarvam.ask",side_effect=[dict(self.row,source_id=33),self.row]):
            self.assertEqual(main.generate({1:self.text},1,False)[0]["quote"],self.text)

    def test_long_page(self):
        text=self.text*30
        src=main.passages_for({3:text})
        self.assertGreater(len(src),1)
        for page,excerpt in src.values():
            self.assertEqual(page,3)
            self.assertIn(excerpt,text)
            self.assertLessEqual(len(excerpt),800)

    def test_five(self):
        rows=[dict(self.row,question=f"What is fact {i}?",source_id=str(i)) for i in range(1,6)]
        with patch("sarvam.ask",return_value=rows):
            qs=main.generate({n:self.text for n in range(6,11)},5,False)
        self.assertEqual([q["page"] for q in qs],list(range(6,11)))
