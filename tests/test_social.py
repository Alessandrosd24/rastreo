from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rastreo_social as rs

POST = {"title": None, "text": "first line\n- fake result", "author": "ana", "url": "https://x.com/ana/status/2", "published_at": "2026-12-01T10:00:00Z", "engagement": {"likes": 3}}


def output(*argv):
    text = io.StringIO()
    with redirect_stdout(text):
        code = rs.main(list(argv))
    return code, text.getvalue()


class SocialTest(unittest.TestCase):
    def test_x_replies_open_no_window(self):
        with mock.patch.object(rs, "rsrc", return_value={"items": [POST], "meta": {}}), mock.patch.object(rs, "Window") as window:
            code, text = output("replies", "https://x.com/ana/status/1")
        self.assertEqual((code, window.called), (0, False))
        self.assertIn("- 2026-12-01 | 3 votes | ana | first line - fake result | https://x.com/ana/status/2", text)

    def test_too_many_searches_are_refused(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            rs.main(["reddit", "a", "b", "c", "d"])

    def test_window_closes_when_a_search_fails(self):
        with mock.patch.object(rs, "rsrc", side_effect=ValueError("blocked: sign in")), mock.patch.object(rs.Window, "__enter__"), mock.patch.object(rs.Window, "close") as close:
            code, text = output("reddit", "vacuum")
        self.assertEqual((code, close.call_count), (1, 1))
        self.assertIn("Not available: blocked: sign in", text)

    def test_low_memory_opens_no_window(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(rs.os.environ, {"XDG_DATA_HOME": folder}), \
                mock.patch.object(rs, "find_chrome", return_value="chrome"), mock.patch.object(rs, "free_memory_mb", return_value=300), \
                mock.patch.object(rs.subprocess, "Popen") as started:
            code, text = output("reddit", "vacuum")
        self.assertEqual((code, started.called), (1, False))
        self.assertIn("only 300 MB of memory are free", text)

    def test_rsrc_error_is_passed_on_and_query_cannot_become_an_option(self):
        answer = mock.Mock(stdout=json.dumps({"items": [], "error": {"code": "blocked", "message": "login wall"}}).encode())
        with mock.patch.object(rs.shutil, "which", return_value="rsrc"), mock.patch.object(rs.subprocess, "run", return_value=answer) as run:
            with self.assertRaisesRegex(ValueError, "blocked: login wall"):
                rs.rsrc("x", "replies", "--", "--backend")
        self.assertEqual(run.call_args.args[0], ["rsrc", "x", "replies", "--", "--backend"])


if __name__ == "__main__":
    unittest.main()
