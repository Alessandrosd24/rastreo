import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest import mock
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rastreo_search as rs

NOW = datetime.now(timezone.utc)
RSS = """<rss><channel>
<item><title>Fresh &amp;amp; new</title><link>https://redirect.example/x</link><pubDate>{fresh}</pubDate><source url="https://paper.example">Paper</source></item>
<item><title>Old</title><link>https://redirect.example/y</link><pubDate>{old}</pubDate><source url="https://paper.example">Paper</source></item>
</channel></rss>""".format(
    fresh=(NOW - timedelta(days=2)).strftime("%a, %d %b %Y %H:%M:%S GMT"),
    old=(NOW - timedelta(days=90)).strftime("%a, %d %b %Y %H:%M:%S GMT"),
)


def answer(text):
    return lambda url, timeout: ("text/xml", text, False)


class SearchTest(unittest.TestCase):
    def test_query_needs_a_language_and_accepts_a_region(self):
        self.assertEqual(rs.parse_query("es-pe:ley: nueva"), ("es", "PE", "ley: nueva"))
        self.assertEqual(rs.parse_query("ko:인공지능"), ("ko", "KR", "인공지능"))
        with self.assertRaises(argparse.ArgumentTypeError):
            rs.parse_query("no language")

    def test_old_results_are_dropped_and_publisher_is_shown(self):
        results, note = rs.search("news", ("en", "US", "x"), 30, 5, 1, answer(RSS))
        self.assertEqual([(title, url) for _, title, url in results], [("Fresh & new", "https://paper.example")])
        self.assertEqual(note, "1 shown of 1")

    def test_zero_days_keeps_everything(self):
        self.assertEqual(len(rs.search("news", ("en", "US", "x"), 0, 5, 1, answer(RSS))[0]), 2)

    def test_broken_and_blocked_sources_are_reported(self):
        def blocked(url, timeout):
            raise urllib.error.HTTPError(url, 403, "", {}, None)
        self.assertEqual(rs.search("news", ("en", "US", "x"), 30, 5, 1, blocked), ([], "unavailable (HTTP 403)"))
        self.assertIn("unexpected answer", rs.search("qiita", ("ja", "JP", "x"), 30, 5, 1, answer("<html>"))[1])
        self.assertIn("unexpected answer", rs.search("news", ("en", "US", "x"), 30, 5, 1, answer("not xml"))[1])

    def test_chinese_and_spanish_editions(self):
        self.assertIn("ceid=CN:zh-Hans", rs.news_url("x", "zh", "CN", 30))
        self.assertIn("ceid=TW:zh-Hant", rs.news_url("x", "zh", "TW", 30))
        self.assertIn("ceid=PE:es-419", rs.news_url("x", "es", "PE", 30))

    def test_web_regions_and_missing_package(self):
        self.assertEqual([rs.web_region(*pair) for pair in (("ko", "KR"), ("ja", "JP"), ("zh", "TW"), ("es", "PE"))], ["kr-kr", "jp-jp", "tw-tzh", "pe-es"])
        with mock.patch.dict(sys.modules, {"ddgs": None}):
            self.assertIn("not installed", rs.search("web", ("en", "US", "x"), 30, 5, 1)[1])

    def test_dates_and_titles(self):
        self.assertEqual(rs.parse_date("2026-12-01T10:00:00.123Z").date().isoformat(), "2026-12-01")
        self.assertIsNone(rs.parse_date("yesterday"))
        self.assertEqual(rs.clean("<em>A</em>\x1b[31m  b"), "A [31m b")
        self.assertEqual(len(rs.clean("x" * 500)), rs.TITLE_CHARS)

    def test_every_topic_uses_known_sources(self):
        for names in rs.TOPICS.values():
            self.assertLessEqual(set(names), set(rs.SOURCES))


if __name__ == "__main__":
    unittest.main()
