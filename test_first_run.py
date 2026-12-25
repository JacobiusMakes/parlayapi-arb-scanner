import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class MissingLibraryTests(unittest.TestCase):
    def test_the_suggested_commands_keep_the_users_arguments(self):
        run = self.without_rich("soccer_italy_serie_a", "--input", "my saved.json")
        tail = "arb_scanner.py soccer_italy_serie_a --input 'my saved.json'"
        self.assertIn("uv run " + tail, run.stderr)
        self.assertIn(".venv/bin/python " + tail, run.stderr)

    def without_rich(self, *args):
        with tempfile.TemporaryDirectory() as folder:
            # A stand-in that fails to import, ahead of any installed copy.
            Path(folder, "rich.py").write_text("raise ImportError('not installed')\n")
            run = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("arb_scanner.py")), *args],
                env=dict(os.environ, PYTHONPATH=folder, PYTHONDONTWRITEBYTECODE="1"),
                capture_output=True, text=True, timeout=60)
        return run

    def test_without_rich_the_program_says_how_to_get_it(self):
        run = self.without_rich("--help")
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("uv run arb_scanner.py", run.stderr)
        self.assertIn("pip install 'rich>=13'", run.stderr)


if __name__ == "__main__":
    unittest.main()
