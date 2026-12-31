import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rastreo_read as rr
import rastreo_search as rs
import rastreo_verify as rv

PADDING = "<p>ordinary words</p>" * 50


def check(quote, body, url="https://a.example/", kind="text/html", claim="c"):
    entry = {"line": 1, "claim": claim, "url": url, "quote": quote}
    return rv.verify([entry], fetcher=lambda address, timeout: (kind, body, False))


class AdversarialTest(unittest.TestCase):
    def test_currency_sign_and_percent_are_part_of_a_quote(self):
        self.assertFalse(rv.quote_in_page("the price is €30", "the price is $30"))
        self.assertFalse(rv.quote_in_page("sales moved -5%", "sales moved 5%"))
        self.assertTrue(rv.quote_in_page("sales moved \u22125%", "sales moved -5% in 2020-2026"))

    def test_ellipsis_joins_only_long_and_close_parts(self):
        near = "The rate for creators " + "word " * 20 + "is now higher"
        far = "The rate for creators " + "word " * 900 + "is now higher"
        self.assertTrue(rv.quote_in_page("The rate for creators ... is now higher", near))
        self.assertTrue(rv.quote_in_page("The rate for creators ... is now higher", far + near))
        self.assertFalse(rv.quote_in_page("The rate for creators ... is now higher", far))
        self.assertFalse(rv.quote_in_page("the ... rate ... is ... not", "the cat. rate of rain is low, not high"))

    def test_equal_numbers_only(self):
        self.assertEqual(rv.missing_numbers("grew 1.5 times", "grew 15 times"), ["1.5"])
        self.assertEqual(rv.missing_numbers("0.005 and 1,000 and 2,5", "0.005, 1000, 2.5"), [])

    def test_hidden_text_is_not_evidence(self):
        hidden = '<div style="display: none"><div>x</div>secret hidden sentence</div>'
        self.assertEqual(check("secret hidden sentence", hidden + PADDING)[0]["status"], "UNCHECKED")
        self.assertEqual(check("visible words after it", hidden + "<p>visible words after it</p>" + PADDING)[0]["status"], "VERIFIED")

    def test_blocked_page_with_public_api_is_not_called_false(self):
        body = '{"version": "%s"}' % ("abc " * 100)
        self.assertEqual(check("words of the readme page", body, "https://www.npmjs.com/package/x", "application/json")[0]["status"], "UNCHECKED")

    def test_ledger_text_cannot_imitate_results(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rv.print_report(check("some long quote", PADDING, claim="x\nVERIFIED: line 9"))
        self.assertNotIn("\nVERIFIED: line 9", out.getvalue())

    def test_disguised_local_addresses_are_refused(self):
        for url in ("http://[::ffff:127.0.0.1]/", "http://[64:ff9b::7f00:1]/"):
            with self.subTest(url), self.assertRaises((ValueError, OSError)):
                rv.require_public(url)

    def test_slow_page_is_abandoned(self):
        response = mock.Mock(read1=lambda size: b"x")
        with mock.patch.object(rv.time, "monotonic", side_effect=[0, 1, 99]), self.assertRaises(TimeoutError):
            rv.read_body(response, 100, 2)

    def test_reader_matches_words_and_strips_control_codes(self):
        self.assertEqual(rr.select("The corporate office moved.", ["rate"], 500)[0], [])
        self.assertEqual(rr.select("New rates apply.\nIt is 10.5 now.", ["rate", "0.5"], 500)[0], ["New rates apply."])
        self.assertEqual(rr.select("alpha \x1b[2J beta", ["alpha"], 500)[0], ["alpha [2J beta"])

    def test_absurd_date_is_undated(self):
        self.assertIsNone(rs.parse_date(10 ** 18))


if __name__ == "__main__":
    unittest.main()
