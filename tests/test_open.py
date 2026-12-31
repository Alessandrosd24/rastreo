from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rastreo_open as ro
import rastreo_verify as rv

LONG = "<html><body><p>" + "real words " * 100 + "</p></body></html>"
GOOD = (None, "", rv.page_text("text/html", LONG), LONG)
THIN = (None, "", "Loading", "<html><body>Loading</body></html>")
BLOCKED = ("UNCHECKED", "HTTP 403", "", "")
RENDERED = (None, "rendered in a browser", GOOD[2], LONG)
COPY = (None, "archived copy from 2026-12-01, not the live page", GOOD[2], LONG)


def opened(page, rendered=None, copy=None):
    with mock.patch.multiple(ro, read_page=lambda *_: page, render=mock.Mock(return_value=rendered),
                             archived=mock.Mock(return_value=copy), require_public=lambda _: None):
        return ro.open_page("https://a.example/", 1), ro.render.called, ro.archived.called


class RouteTest(unittest.TestCase):
    def test_human_check_page_is_not_content(self):
        wall = (None, "", "Reddit - Prove your humanity. Complete the challenge below.", "")
        with mock.patch.object(ro, "read_page", return_value=wall), mock.patch.object(ro, "other_route", return_value=None):
            self.assertEqual(ro.open_page("https://www.reddit.com/r/a/comments/b/", 5)[0], "UNCHECKED")

    def test_good_page_uses_no_other_route(self):
        self.assertEqual(opened(GOOD), (GOOD, False, False))

    def test_javascript_page_is_rendered(self):
        self.assertEqual(opened(THIN, RENDERED, COPY), (RENDERED, True, False))

    def test_refused_page_goes_to_the_archive_and_never_to_the_browser(self):
        self.assertEqual(opened(BLOCKED, RENDERED, COPY), (COPY, False, True))

    def test_failure_is_reported_when_no_route_works(self):
        self.assertEqual(opened(BLOCKED)[0], BLOCKED)

    def test_private_address_reaches_no_route(self):
        with mock.patch.multiple(ro, render=mock.DEFAULT, archived=mock.DEFAULT) as routes:
            self.assertIsNone(ro.other_route("http://127.0.0.1/admin", 1, BLOCKED))
            self.assertFalse(routes["render"].called or routes["archived"].called)

    @unittest.skipUnless(ro.find_browser(), "needs a browser")
    def test_browser_cannot_reach_this_computer(self):
        hits = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(LONG.encode())

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            results = [ro.render(f"http://{host}:{server.server_port}/") for host in ("127.0.0.1", "localhost")]
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual((results, hits), ([None, None], []))


class ArchiveTest(unittest.TestCase):
    def copy(self, status, body=LONG):
        found = {"archived_snapshots": {"closest": {"status": status, "timestamp": "20261201120000"}}}
        return ro.archived("https://a.example/", 1, fetcher=lambda url, _: ("application/json", json.dumps(found), False) if "available" in url else ("text/html", body, False))

    def test_copy_is_labelled_with_its_date(self):
        self.assertIn("archived copy from 2026-12-01", self.copy("200")[1])

    def test_failed_or_challenge_copies_are_refused(self):
        self.assertIsNone(self.copy("403"))
        self.assertIsNone(self.copy("200", "<p>Verify you are human</p>"))


class VideoTest(unittest.TestCase):
    def test_written_captions_come_before_automatic_ones(self):
        files = [{"ext": "json3", "url": "u"}]
        info = {"language": "en", "subtitles": {"live_chat": files, "es": files}, "automatic_captions": {"en-orig": files}}
        self.assertEqual(ro.pick_captions(info)[0], "captions in es")
        self.assertEqual(ro.pick_captions({**info, "subtitles": {}})[0], "automatic captions in en-orig")

    def test_dubbed_tracks_do_not_replace_the_spoken_language(self):
        files = [{"ext": "json3", "url": "u"}]
        info = {"language": "en-US", "automatic_captions": {"ar-orig": files, "en-orig": files}}
        self.assertEqual(ro.pick_captions(info)[0], "automatic captions in en-orig")

    def test_caption_formats_become_plain_text(self):
        events = json.dumps({"events": [{"segs": [{"utf8": "hello "}, {"utf8": "there"}]}, {}]})
        self.assertEqual(ro.caption_text("application/json", events), "hello there")
        self.assertEqual(ro.caption_text("text/vtt", "WEBVTT\n\n1\n00:01 --> 00:02\n<c>hello</c> there"), "hello there")


class SecondLookTest(unittest.TestCase):
    def results(self, status, quote):
        item = {"url": "https://a.example/", "quote": quote, "status": status, "detail": ""}
        return rv.second_look([item], lambda _: COPY)[0]

    def test_other_route_can_confirm_and_says_how(self):
        item = self.results("UNCHECKED", "real words real words")
        self.assertEqual(item["status"], "VERIFIED")
        self.assertIn("archived copy", item["detail"])

    def test_absent_quote_and_dead_link_keep_their_status(self):
        self.assertEqual(self.results("NOT_FOUND", "words that are not there")["status"], "NOT_FOUND")
        self.assertEqual(self.results("DEAD_LINK", "real words real words")["status"], "DEAD_LINK")


if __name__ == "__main__":
    unittest.main()
