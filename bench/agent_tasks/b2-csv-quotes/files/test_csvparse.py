import unittest

from csvparse import load, parse_line


class CsvTest(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(parse_line("a,b,c"), ["a", "b", "c"])

    def test_quoted_comma(self):
        self.assertEqual(parse_line('"Doe, John",Kazan'), ["Doe, John", "Kazan"])

    def test_doubled_quote(self):
        self.assertEqual(parse_line('"say ""hi""",2'), ['say "hi"', "2"])

    def test_load(self):
        text = 'name,city\n"Doe, John",Kazan\n'
        self.assertEqual(load(text), [{"name": "Doe, John", "city": "Kazan"}])


if __name__ == "__main__":
    unittest.main()
