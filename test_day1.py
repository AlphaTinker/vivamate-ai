import unittest, os, json
from unittest.mock import patch
import pymupdf, httpx
import test_app
import main

def pdf(*pages):
    with pymupdf.open() as doc:
        for text in pages:
            doc.new_page().insert_textbox((45,45,540,760),text)
        return doc.tobytes()

class Documents(unittest.TestCase):
    setUp=test_app.Checks.setUp

    def upload(self,data,mode="offline",count=1):
        return self.c.post("/start",data=dict(mode=mode,count=count),files={"file":("notes.pdf",data)})

    def test_offline(self):
        with patch("sarvam.call",side_effect=AssertionError):
            r=self.c.post("/start",data=dict(mode="offline",count=5))
            self.assertEqual(len(r.json()["cards"]),5)
    def test_pages(self):
        data=pdf("", "TCP acknowledgement confirms receipt of the initial sequence number. Each SYN consumes one sequence number.")
        r=self.upload(data).json()
        self.assertEqual(r["cards"][0]["page"],2)
        self.assertTrue(r["warnings"])
    def test_blank(self):
        self.assertEqual(self.upload(pdf("")).status_code,422)
    def test_too_many_pages(self):
        self.assertEqual(self.upload(pdf(*(["test"]*21))).status_code,422)
    def test_size(self):
        self.assertEqual(self.upload(b'%PDF'+b'x'*5000000).status_code,422)
    def test_count(self):
        self.assertEqual(self.c.post("/start",data={"count":6}).status_code,422)
    def test_no_key(self):
        with patch.dict(os.environ,SARVAM_API_KEY=""):
            self.assertEqual(self.c.post("/start").status_code,503)
    def test_fake_quote(self):
        self.quiz["questions"][0]["quote"]="This passage does not exist anywhere."
        with patch("sarvam.ask",return_value=self.quiz):
            self.assertEqual(self.c.post("/start").status_code,502)
    def test_api_contract(self):
        data=pdf("The source notes describe the TCP handshake. Each SYN consumes one sequence number. A final ACK confirms receipt.")
        def fake(url,headers,timeout,json):
            self.assertEqual(url,"https://api.sarvam.ai/v1/chat/completions")
            self.assertEqual(headers["api-subscription-key"],"dummy")
            self.assertEqual(json["model"],"sarvam-105b")
            self.assertIn("Each SYN",json["messages"][1]["content"])
            return httpx.Response(200,request=httpx.Request("POST",url),json=reply)
        reply={"choices":[{"message":{"content":json.dumps(self.quiz)}}]}
        with patch.dict(os.environ,SARVAM_API_KEY="dummy"),patch("httpx.post",side_effect=fake):
            result=self.upload(data,"sarvam")
            self.assertEqual(result.status_code,200)
            self.assertNotIn("quote",result.text)
    def test_invalid_model_json(self):
        with patch("sarvam.call",return_value={"choices":[{"message":{"content":"oops"}}]}):
            self.assertEqual(self.c.post("/start").status_code,502)
