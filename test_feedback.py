import unittest
from unittest.mock import patch
import test_app, main, documents

class FeedbackTests(unittest.TestCase):
    setUp=test_app.Checks.setUp

    def test_heading(self):
        text="OPERATING SYSTEM Overview of operating System An Operating System (OS) is an interface between a computer user and computer hardware."
        row=documents.recall({1:text},1)[0]
        self.assertEqual(row["term"],"Operating System")
        self.assertNotIn("Overview",row["quote"])
        self.assertNotIn("____",row["question"])
        print(row["question"])

    def test_repair(self):
        with patch("sarvam.ask",side_effect=[self.quiz,{},dict(self.grade,missing="Explain what the ACK confirms.",evidence="invented")]) as ask:
            sid=self.c.post("/start").json()["id"]
            r=self.c.post(f"/grade/{sid}/0",json={"text":"ACK confirms receipt","attempt":1})
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["evidence"],"ACK confirms receipt")
            self.assertEqual(r.json()["missing"],"Explain what the ACK confirms.")
            self.assertEqual(ask.call_count,3)
            self.assertIn("properties",ask.call_args_list[1].kwargs["schema"])

    def test_failure_keeps_attempt(self):
        with patch("sarvam.ask",side_effect=[self.quiz,{}, {},self.grade]):
            sid=self.c.post("/start").json()["id"]
            def submit():
                return self.c.post(f"/grade/{sid}/0",json={"text":"TCP answer","attempt":1})
            r=submit()
            self.assertEqual(r.status_code,502)
            self.assertIn("hint",r.text)
            self.assertEqual(submit().status_code,200)

    def test_missing_list(self):
        with patch("sarvam.ask",return_value=dict(self.grade,missing=["SYN","ACK"])):
            self.assertEqual(main.assess("test",{})["missing"],"SYN, ACK")
