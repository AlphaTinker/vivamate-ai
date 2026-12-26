import unittest
from main import is_non_answer

class MultilingualTests(unittest.TestCase):

    def test_telugu_non_answer(self):
        self.assertTrue(is_non_answer(
            "\u0c24\u0c46\u0c32\u0c3f\u0c2f\u0c26\u0c41"
        ))

    def test_telugu_non_answer_sentence(self):
        self.assertTrue(is_non_answer(
            "\u0c28\u0c3e\u0c15\u0c41 "
            "\u0c24\u0c46\u0c32\u0c3f\u0c2f\u0c26\u0c41"
        ))

    def test_curly_apostrophe(self):
        self.assertTrue(is_non_answer("I don\u2019t know."))

    def test_partial_knowledge(self):
        self.assertFalse(is_non_answer(
            "I don't know everything but the OS manages memory."
        ))

    def test_roman_telugu(self):
        self.assertTrue(is_non_answer("Naaku teliyadu."))

if __name__ == "__main__":
    unittest.main()
