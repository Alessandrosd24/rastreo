import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest import mock
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rastreo_verify as rv

FILLER = "<p>" + "Background text about the release. " * 20 + "</p>"
PAGES = {
    "https://a.example/ok": ("text/html", f"<p>Python&nbsp;3.7 <b>guarantees</b> insertion\n order.[1] It is final.</p>{FILLER}", False),
    "https://b.example/copy": ("text/html", f"<p>Python 3.7 guarantees insertion order.</p>{FILLER}", False),
    "https://a.example/zh": ("text/html", f"<p>字典保持插入顺序，从 3.7 开始。</p>{FILLER}", False),
    "https://a.example/count": ("text/html", f"<p>15 users reported the crash</p>{FILLER}", False),
    "https://a.example/app": ("text/html", "<script>var x = 'the answer is hidden here'</script><p>Loading</p>", False),
    "https://a.example/big": ("text/plain", "start " * 100, True),
}


def fake_fetch(url, timeout):
    if url in PAGES:
        return PAGES[url]
    raise urllib.error.HTTPError(url, 404 if "gone" in url else 403, "", {}, None)


def status(url, quote, claim="a claim"):
    entry = {"line": 1, "claim": claim, "url": url, "quote": quote}
    return rv.verify([entry], fetcher=fake_fetch)[0]["status"]


class VerifyTest(unittest.TestCase):
    def test_quote_survives_markup_spacing_and_footnotes(self):
        self.assertEqual(status("https://a.example/ok", "python 3.7 guarantees insertion order. It is final"), "VERIFIED")

    def test_ellipsis_must_match_in_order(self):
        self.assertEqual(status("https://a.example/ok", "Python 3.7 ... It is final"), "VERIFIED")
        self.assertEqual(status("https://a.example/ok", "It is final ... Python 3.7"), "NOT_FOUND")

    def test_chinese_quote(self):
        self.assertEqual(status("https://a.example/zh", "字典保持插入顺序"), "VERIFIED")

    def test_number_does_not_match_inside_a_longer_number(self):
        self.assertEqual(status("https://a.example/count", "5 users reported the crash"), "NOT_FOUND")

    def test_invented_quote_is_not_found(self):
        self.assertEqual(status("https://a.example/ok", "Python 3.6 guarantees insertion order"), "NOT_FOUND")

    def test_blocked_dead_and_unreadable_pages_are_not_confused(self):
        self.assertEqual(status("https://a.example/gone", "any quote at all"), "DEAD_LINK")
        self.assertEqual(status("https://a.example/blocked", "any quote at all"), "UNCHECKED")
        self.assertEqual(status("https://a.example/app", "the answer is hidden here"), "UNCHECKED")
        self.assertEqual(status("https://a.example/big", "something after the cut"), "UNCHECKED")

    def test_claim_number_missing_from_quote(self):
        self.assertEqual(rv.missing_numbers("Costs 1,500 since 2026", "priced at 1.500"), ["2026"])
        self.assertEqual(rv.missing_numbers("Since Python 3.7", "guaranteed order"), ["3.7"])

    def test_same_text_on_two_sites_is_one_source(self):
        quote = "Python 3.7 guarantees insertion order"
        rows = [{"line": n, "claim": "c", "url": url, "quote": quote} for n, url in enumerate(("https://a.example/ok", "https://b.example/copy"))]
        self.assertEqual(rv.shared_quotes(rv.verify(rows, fetcher=fake_fetch)), [["a.example", "b.example"]])

    def test_bad_ledger_lines_are_reported(self):
        rows = rv.load_ledger(["nope", "[]", '{"claim": "c", "url": "u"}', '{"claim": "c", "url": "u", "quote": "yes"}', ""])
        self.assertEqual(len([row for row in rows if "problem" in row]), 4)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            rv.print_report(rv.verify(rows, fetcher=fake_fetch))
        self.assertIn("4 INVALID", output.getvalue())

    def test_local_addresses_and_schemes_are_refused(self):
        for url in ("http://127.0.0.1/", "http://localhost:8080/", "http://169.254.169.254/latest", "http://[::1]/", "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=url):
                rv.fetch(url, 1)

    def test_pdf_without_the_optional_reader_is_unchecked(self):
        def pdf(url, timeout):
            return "text/plain", rv.pdf_text(b"%PDF-1.4"), False
        entry = {"line": 1, "claim": "c", "url": "https://a.example/x.pdf", "quote": "some quote in a pdf"}
        with mock.patch.dict(sys.modules, {"pdfminer.high_level": None}):
            self.assertEqual(rv.verify([entry], fetcher=pdf)[0]["status"], "UNCHECKED")

    def test_public_api_addresses(self):
        self.assertEqual(rv.public_api("https://pypi.org/project/requests/"), "https://pypi.org/pypi/requests/json")
        self.assertEqual(rv.public_api("https://www.npmjs.com/package/@types/node"), "https://registry.npmjs.org/@types/node/latest")
        self.assertEqual(rv.public_api("https://pypi.org.evil.example/project/x"), "https://pypi.org.evil.example/project/x")

    def test_dominant_site_is_reported(self):
        def rows(*hosts):
            return [{"status": "VERIFIED", "url": f"https://{host}/x"} for host in hosts]
        self.assertEqual(rv.dominant_site(rows("a.example", "a.example", "b.example")), ("a.example", 2, 3))
        self.assertIsNone(rv.dominant_site(rows("a.example", "a.example", "b.example", "c.example")))
        self.assertIsNone(rv.dominant_site([]))

    def test_redirect_to_local_address_is_refused(self):
        with self.assertRaises(ValueError):
            rv.PublicRedirects().redirect_request(None, None, 302, "", {}, "http://127.0.0.1/admin")


if __name__ == "__main__":
    unittest.main()
