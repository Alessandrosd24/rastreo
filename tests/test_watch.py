from contextlib import redirect_stdout
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install
import rastreo_search as rs
import rastreo_watch as rw


def output(*argv):
    text = io.StringIO()
    with redirect_stdout(text):
        code = rw.main(list(argv))
    return code, text.getvalue()


class WatchTest(unittest.TestCase):
    def test_private_address_is_refused_before_any_program_runs(self):
        with mock.patch.object(rw, "run") as run:
            code, text = output("http://127.0.0.1/video", "--frames", "2")
        self.assertEqual((code, run.called), (1, False))
        self.assertIn("private or local address refused", text)

    def test_missing_program_is_named(self):
        with mock.patch.object(rw.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "yt-dlp is not installed"):
                rw.run(["yt-dlp"], 1)

    def test_too_long_video_is_explained(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(rw, "run"):
            with self.assertRaisesRegex(ValueError, "longer than 30 minutes"):
                rw.download("https://a.example/", "wa", folder, 30)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
    def test_images_are_spread_over_the_video(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "clip.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=8:size=320x240:rate=5", str(video)], check=True)
            saved = rw.frames(video, 2, folder)
            self.assertEqual([round(moment) for moment, _ in saved], [2, 6])
            self.assertTrue(all(path.stat().st_size for _, path in saved))


class ListenTest(unittest.TestCase):
    def test_model_is_chosen_by_language(self):
        self.assertEqual([rw.model_for(code) for code in ("es-PE", "de", "ru", "zh", "xx")], ["en-es-it-pt", "fr-de", "en-ru-uk", "zh", None])

    def test_language_is_detected_only_when_not_given(self):
        for given, expected in (("", ["ffmpeg", "detect", "text"]), ("es", ["ffmpeg", "text"])):
            steps = []

            def run(command, timeout, given=None):
                steps.append(command[1] if command[0] == "rastreo-listen" else command[0])
                return {"detect": b"es\n", "text": b" hola a todos\n"}.get(steps[-1], b"audio")

            with mock.patch.object(rw, "run", run), mock.patch.object(rw, "model_file", str), mock.patch.object(rw.shutil, "which", return_value="x"):
                self.assertEqual(rw.listen("a.mp3", given), ("es", "hola a todos"))
            self.assertEqual(steps, expected)


class PackageTest(unittest.TestCase):
    def test_every_script_is_installed(self):
        root = Path(install.__file__).parent
        self.assertLessEqual({path.name for path in root.glob("rastreo_*.py")}, set(install.FILES))

    def test_bing_gets_no_china_edition(self):
        self.assertNotIn("cc=", rs.bing_url("x", "zh", "CN"))
        self.assertIn("cc=PE", rs.bing_url("x", "es", "PE"))


if __name__ == "__main__":
    unittest.main()
