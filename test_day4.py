import io
import unittest
import zipfile
from unittest.mock import patch

import main
import test_app
from test_day1 import pdf


TEXT = "Each SYN consumes one sequence number. The final ACK confirms receipt of the server sequence number."


def package(parts):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, body in parts.items():
            archive.writestr(path, body)
    return buffer.getvalue()


def slides():
    return package({
        "ppt/presentation.xml": '<presentation xmlns:r="urn:rel"><sldIdLst>'
            '<sldId r:id="b"/><sldId r:id="a"/></sldIdLst></presentation>',
        "ppt/_rels/presentation.xml.rels": '<Relationships>'
            '<Relationship Id="a" Type="urn:t/slide" Target="slides/slide1.xml"/>'
            '<Relationship Id="b" Type="urn:t/slide" Target="slides/slide2.xml"/></Relationships>',
        "ppt/slides/slide1.xml": f"<slide><t>{TEXT}</t></slide>",
        "ppt/slides/slide2.xml": "<slide><t>Unselected content</t></slide>",
    })


class Materials(unittest.TestCase):
    setUp = test_app.Checks.setUp

    def submit(self, files, ranges="", mode="offline", count=1):
        return self.c.post("/start", files=[("file", f) for f in files],
                           data=dict(ranges=ranges, mode=mode, count=count))

    def test_large_pdf_original_page(self):
        raw = pdf(*(["Skip this page"]*49+[TEXT]))
        raw = raw.replace(b"%%EOF", b"%" + b"x"*5_010_000 + b"\n%%EOF")
        response = self.submit([("Exact name.PDF", raw)], "50")
        self.assertEqual(response.status_code, 200, response.text)
        card = response.json()["cards"][0]
        self.assertEqual((card["filename"], card["unit"], card["page"]), ("Exact name.PDF", "Page", 50))

    def test_reordered_slides_and_private_filenames(self):
        name = "వివా notes (2).pptx"
        quiz = dict(question="Why send the final ACK?", source_id=2, concepts=["SYN", "ACK"],
                    filename="invented", page=99)
        with patch("sarvam.ask", side_effect=[quiz, self.grade]) as ask:
            start = self.submit([("one.txt", b"Other material. "*8), (name, slides())], ";2", "sarvam")
            sid = start.json()["id"]
            url = f"/grade/{sid}/0"
            first = self.c.post(url, json=dict(text="TCP confirms", attempt=1))
            self.assertNotIn("filename", first.json())
            last = self.c.post(url, json=dict(text="TCP confirms", attempt=2)).json()
            self.assertEqual((last["filename"], last["unit"], last["page"], last["quote"]),
                             (name, "Slide", 2, TEXT))
            self.assertNotIn(name, str(ask.call_args_list))
            self.assertNotIn("Unselected content", str(ask.call_args_list))
            self.assertEqual(ask.call_count, 2)

    def test_txt_and_docx_sections(self):
        doc = package({"word/document.xml": "<document><p><t>The operating sys</t><t>tem is "
                       "an interface between a computer user and computer hardware.</t></p></document>"})
        response = self.submit([("a.txt", b"x"*3500 + TEXT.encode()), ("b.docx", doc)], "2;1", count=2)
        cards = response.json()["cards"]
        self.assertEqual([(c["filename"], c["page"]) for c in cards], [("a.txt",2), ("b.docx",1)])
        self.assertTrue(all(c["unit"] == "Section" for c in cards))
        self.assertIn("operating system", cards[1]["quote"])

    @patch("sarvam.ask")
    def test_invalid_selections_and_aggregate_limits(self, ask):
        item = ("a.txt", TEXT.encode())
        for spec in ["0","1-0","1,1","1-2","1;2","1,", "1.5", "-1", "1-1,1"]:
            self.assertEqual(self.submit([item], spec, "sarvam").status_code, 422, spec)
        for batch in [[item, item], [(f"{i}.txt", TEXT.encode()) for i in range(6)], [("many.txt", b"x"*70000), item],
                      [("a.txt", b"x"*3000000), ("b.txt", b"x"*3000000)]]:
            ranges = "1;1" if len(batch[-1][1]) > 100000 else ""
            self.assertEqual(self.submit(batch, ranges, "sarvam").status_code, 422)
        ask.assert_not_called()

    @patch("sarvam.ask")
    def test_reject_unsafe_documents(self, ask):
        for name, raw in [
            ("wrong.txt", b"\xff"*100), ("../file.txt", TEXT.encode()), ("x.docx", b"PK\x03\x04"),
            ("bad.pptx", package({})), ("x.exe", TEXT.encode()),
            ("x.docx", package({"word/document.xml": "<p>"*130+"<t>"+TEXT+"</t>"+"</p>"*130})),
            ("x.docx", package({"word/document.xml": "<!DOCTYPE x [<!ENTITY a 'abcd'>]><x>&a;</x>"})),
            ("x.docx", package({"word/document.xml": "<p><t>"+"x"*2_000_000+"</t></p>"})),
        ]:
            self.assertEqual(self.submit([(name,raw)], mode="sarvam").status_code, 422, name)
        ask.assert_not_called()


class Grading(unittest.TestCase):
    setUp = test_app.Checks.setUp

    def retry(self, first, second, **changes):
        full = dict(self.grade, correct=4, complete=3, **changes)
        with patch("sarvam.ask", side_effect=[self.quiz, self.grade, full]) as ask:
            sid = self.c.post("/start").json()["id"]
            url = f"/grade/{sid}/0"
            self.assertEqual(self.c.post(url, json=dict(text=first, attempt=1)).json()["score"], 7)
            final = self.c.post(url, json=dict(text=second, attempt=2)).json()
            self.assertEqual(ask.call_count, 3)
            self.assertNotIn("improvement", final)
            self.assertNotIn("improvement", main.read(sid)[0][0]["history"][-1])
            return final["score"]

    def test_paraphrase_and_unverifiable_gain(self):
        for after, extra in [("TCP acknowledges receipt", {"improvement":"acknowledges"}),
                             ("TCP acknowledges receipt", {}),
                             ("The ACK verifies arrival", {"improvement":"None"}),
                             ("ACK confirms the SYN", {"improvement":"invented"})]:
            self.assertEqual(self.retry("TCP confirms receipt", after, **extra), 7)

    def test_formula_spacing_and_correction(self):
        self.assertEqual(self.retry("ACK = x + 1", "ACK=x+1", improvement="ACK=x+1"), 7)
        self.assertEqual(self.retry("ACK = x - 1", "ACK = x + 1", improvement="x + 1"), 10)

    def test_relationship_reversal_and_repetition(self):
        self.assertEqual(self.retry("Heat causes friction", "Friction causes heat",
                                    improvement="Friction causes heat"), 10)
        self.assertEqual(self.retry("TCP confirms receipt", "TCP confirms receipt TCP confirms receipt", improvement="receipt TCP"), 7)

    def test_partial_leaks_never_reach_report(self):
        for key, clue in [("missing","Add １ to the initial value"), ("probe","Try x + 1?"),
                          ("hint","Increment it by one"), ("probe","Think of SYN"),
                          ("missing","Consider the handshake")]:
            grade = dict(self.grade, english="The handshake confirms reception of the SYN.")
            grade[key] = clue
            with patch("sarvam.ask", side_effect=[self.quiz, grade]) as ask:
                sid = self.c.post("/start").json()["id"]
                first = self.c.post(f"/grade/{sid}/0", json=dict(text="TCP confirms", attempt=1))
                self.assertEqual(first.status_code, 200)
                self.assertNotIn(clue, first.text)
                self.assertNotIn(clue, self.c.get("/report/"+sid).text)
                self.assertEqual(ask.call_count, 2)
