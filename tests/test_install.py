import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install


def run(home, *arguments):
    with mock.patch.object(Path, "home", return_value=Path(home)), mock.patch.object(sys, "argv", ["install.py", *arguments]):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                install.main()
            except SystemExit as stop:
                return stop.code
    return 0


class InstallTest(unittest.TestCase):
    def test_fresh_install_copies_every_file(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(run(home, "agents"), 0)
            for name in install.FILES:
                self.assertTrue((Path(home) / ".agents/skills/rastreo" / name).is_file(), name)

    def test_changed_file_is_preserved_then_backed_up_with_update(self):
        with tempfile.TemporaryDirectory() as home:
            run(home, "claude")
            skill = Path(home) / ".claude/skills/rastreo/SKILL.md"
            skill.write_text("my edits", encoding="utf-8")
            self.assertEqual(run(home, "claude"), 1)
            self.assertEqual(skill.read_text(encoding="utf-8"), "my edits")
            self.assertEqual(run(home, "claude", "--update"), 0)
            self.assertEqual(skill.with_name("SKILL.md.bak").read_text(encoding="utf-8"), "my edits")
            self.assertEqual(skill.read_bytes(), (Path(install.__file__).parent / "SKILL.md").read_bytes())

    def test_update_never_overwrites_an_older_backup(self):
        with tempfile.TemporaryDirectory() as home:
            run(home, "claude")
            skill = Path(home) / ".claude/skills/rastreo/SKILL.md"
            skill.with_name("SKILL.md.bak").write_text("old backup", encoding="utf-8")
            skill.write_text("my edits", encoding="utf-8")
            self.assertEqual(run(home, "claude", "--update"), 1)
            self.assertEqual(skill.read_text(encoding="utf-8"), "my edits")


if __name__ == "__main__":
    unittest.main()
