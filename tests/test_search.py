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


BING = """<rss><channel><item><title>Piece</title>
<link>http://www.bing.com/news/apiclick.aspx?ref=x&amp;url=https%3a%2f%2fpaper.example%2fa%3fid%3d1&amp;c=1</link></item></channel></rss>"""


def answer(text):
    return lambda url, timeout: ("text/xml", text, False)


class SearchTest(unittest.TestCase):
    def test_github_limit_falls_back_to_the_gh_program(self):
        def refuse(url, timeout):
            raise urllib.error.HTTPError(url, 403, "", {}, None)

        with mock.patch.object(rs.shutil, "which", return_value="gh"), mock.patch.object(rs.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout=b"{}")
            self.assertEqual(rs.fetch_politely("github", "https://api.github.com/x", 5, refuse)[1], "{}")
            run.return_value = mock.Mock(returncode=1, stdout=b"")
            with self.assertRaises(urllib.error.HTTPError):
                rs.fetch_politely("github", "https://api.github.com/x", 5, refuse)

    def test_query_needs_a_language_and_accepts_a_region(self):
        self.assertEqual(rs.parse_query("es-pe:ley: nueva"), ("es", "PE", "ley: nueva"))
        self.assertEqual(rs.parse_query("ko:인공지능"), ("ko", "KR", "인공지능"))
        with self.assertRaises(argparse.ArgumentTypeError):
            rs.parse_query("no language")

    def test_old_results_are_dropped_and_publisher_is_shown(self):
        results, note = rs.search("news", ("en", "US", "x"), 30, 5, 1, answer(RSS))
        self.assertEqual([(title, url) for _, title, url in results], [("Fresh & new", "no article link, site:paper.example")])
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

    def test_bing_news_gives_the_article_address(self):
        results, _ = rs.search("bingnews", ("en", "US", "x"), 30, 5, 1, answer(BING))
        self.assertEqual(results, [("undated", "Piece", "https://paper.example/a?id=1")])

    def test_github_repositories_keep_stars_and_window(self):
        page = '{"items": [{"full_name": "a/b", "stargazers_count": 7, "description": null, "html_url": "https://github.com/a/b", "pushed_at": "%s"}]}' % NOW.isoformat()
        results, _ = rs.search("github", ("en", "US", "x"), 30, 5, 1, answer(page))
        self.assertEqual([row[1:] for row in results], [("a/b (7 stars)", "https://github.com/a/b")])
        self.assertIn("pushed%3A%3E%3D", rs.github_url("repositories", "x", 30, "pushed"))

    def test_forum_waits_once_when_asked(self):
        calls = []
        def busy(url, timeout):
            calls.append(url)
            raise urllib.error.HTTPError(url, 429, "", {"Retry-After": "3"}, None)
        with mock.patch.object(rs.time, "sleep") as sleep, mock.patch.dict(rs.SOURCES, {"forum a.example": rs.forum_source("a.example")}):
            self.assertEqual(rs.search("forum a.example", ("en", "US", "x"), 30, 5, 1, busy)[1], "unavailable (HTTP 429)")
        self.assertEqual((len(calls), sleep.call_args.args), (2, (4,)))

    def test_dates_and_titles(self):
        self.assertEqual(rs.parse_date("2026-12-01T10:00:00.123Z").date().isoformat(), "2026-12-01")
        self.assertIsNone(rs.parse_date("yesterday"))
        self.assertEqual(rs.clean("<em>A</em>\x1b[31m  b"), "A [31m b")
        self.assertEqual(len(rs.clean("x" * 500)), rs.TITLE_CHARS)

    def test_network_search_changes_engine_and_keeps_only_that_site(self):
        asked = []

        class DDGS:
            def __init__(self, **_):
                pass

            def text(self, words, **options):
                asked.append((words, options["backend"], options["timelimit"]))
                if options["backend"] == "auto":
                    raise RuntimeError("No results found.")
                return [{"title": "copy", "href": "https://notreddit.com/a"}, {"title": "thread", "href": "https://www.reddit.com/r/a/comments/1"}]

        with mock.patch.dict(sys.modules, {"ddgs": mock.Mock(DDGS=DDGS)}):
            rows, note = rs.search("reddit", ("en", "US", "robot vacuum"), 30, 5, 1)
        self.assertEqual([url for *_, url in rows], ["https://www.reddit.com/r/a/comments/1"])
        self.assertEqual(asked, [("site:reddit.com robot vacuum", "auto", "y"), ("site:reddit.com robot vacuum", "brave", "y")])
        self.assertIn("can be years old", note)

    def test_post_dates_come_from_the_post_number(self):
        self.assertEqual(rs.post_date("https://x.com/jack/status/1212092628029698048"), "2019-12-31")
        self.assertEqual(rs.post_date("https://www.tiktok.com/@scout2015/video/6718335390845095173"), "2019-07-27")
        self.assertEqual(rs.post_date("https://www.reddit.com/r/a/comments/1buf3ru/x/"), "undated")

    def test_youtube_without_yt_dlp_is_explained(self):
        with mock.patch.object(rs.shutil, "which", return_value=None):
            self.assertIn("not installed", rs.search("youtube", ("en", "US", "x"), 30, 5, 1)[1])

    def test_every_topic_uses_known_sources(self):
        for names in rs.TOPICS.values():
            self.assertLessEqual(set(names), set(rs.SOURCES))
        self.assertEqual(set(rs.TOPICS), set(rs.HINTS))

    def test_any_forum_or_stack_site(self):
        _, url, items = rs.forum_source("discuss.example")
        self.assertIn(f"after%3A{NOW - timedelta(days=30):%Y-%m-%d}", url("x", "en", "US", 30))
        self.assertEqual(list(items('{"topics": [{"title": "T", "id": 4, "created_at": "d"}]}')), [("T", "https://discuss.example/t/4", "d")])
        self.assertIn("site=cooking", rs.stack_source("cooking")[1]("x", "en", "US", 30))
        for bad in ("https://a.example", "a.example/path", "a.example:80", "user@a"):
            with self.subTest(bad), self.assertRaises(argparse.ArgumentTypeError):
                rs.site_name(bad)


if __name__ == "__main__":
    unittest.main()
