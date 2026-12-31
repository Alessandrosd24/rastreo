from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rastreo_read as rr
from rastreo_verify import page_text, quote_in_page

HTML = """<html><head><script>{"datePublished": "2026-12-03T10:00:00Z"}</script></head><body>
<h1>Rates</h1><p>Nothing useful here.</p><p>The <b>rate</b> is
0.0038 since July.</p>
<table><tr><td>1</td><td>5</td></tr></table><p>价格 从七月起 上涨。</p></body></html>"""


def reader(url, timeout):
    if "dead" in url:
        return "DEAD_LINK", "HTTP 404", "", ""
    return None, "", page_text("text/html", HTML), HTML


class ReadTest(unittest.TestCase):
    def test_blocked_reddit_thread_names_the_tool_that_can_read_it(self):
        def refused(url, timeout):
            return "UNCHECKED", "HTTP 403", "", ""

        self.assertIn("rastreo_social.py thread", rr.report("https://www.reddit.com/r/webdev/comments/abc/x", ["a"], 800, 5, refused))
        self.assertNotIn("rastreo_social.py", rr.report("https://example.com/r/webdev/comments/abc", ["a"], 800, 5, refused))

    def test_table_cell_comes_with_its_row(self):
        text = "Language\nSpanish\n5.7%\n30 MB\nItalian\n9.1%"
        found = rr.select(text, ["Spanish"], 800)[0]
        self.assertEqual(found, ["Spanish 5.7% 30 MB Italian"])
        self.assertTrue(quote_in_page(found[0], text))

    def test_only_matching_passages_with_date(self):
        text = rr.report("https://a.example", ["rate is", "0.0038"], 1000, 1, reader)
        self.assertIn("- The rate is 0.0038 since July.", text)
        self.assertIn("2026-12-03", text)
        self.assertNotIn("Nothing useful", text)

    def test_printed_passage_passes_the_verifier(self):
        found, _ = rr.select(page_text("text/html", HTML), ["0.0038"], 1000)
        self.assertTrue(quote_in_page(found[0], page_text("text/html", HTML)))

    def test_table_cells_do_not_merge_into_one_number(self):
        self.assertFalse(quote_in_page("15", page_text("text/html", HTML)))

    def test_chinese_terms(self):
        self.assertEqual(rr.select(page_text("text/html", HTML), ["上涨"], 1000)[0], ["价格 从七月起 上涨。"])

    def test_budget_keeps_the_best_passage(self):
        text = "\n".join(["alpha " + "x" * 200, "alpha beta " + "y" * 200, "alpha " + "z" * 200])
        found, total = rr.select(text, ["alpha", "beta"], 250)
        self.assertEqual((len(found), total, "beta" in found[0]), (1, 3, True))

    def test_missing_terms_and_dead_pages_are_reported(self):
        self.assertIn("None of the terms appear", rr.report("https://a.example", ["zebra"], 1000, 1, reader))
        self.assertIn("DEAD_LINK: HTTP 404", rr.report("https://a.example/dead", ["x"], 1000, 1, reader))


if __name__ == "__main__":
    unittest.main()
