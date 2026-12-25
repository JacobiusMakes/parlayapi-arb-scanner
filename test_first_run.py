import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class MissingLibraryTests(unittest.TestCase):
    def test_without_rich_the_program_says_how_to_get_it(self):
        with tempfile.TemporaryDirectory() as folder:
            # A stand-in that fails to import, ahead of any installed copy.
            Path(folder, "rich.py").write_text("raise ImportError('not installed')\n")
            run = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("arb_scanner.py")), "--help"],
                env=dict(os.environ, PYTHONPATH=folder, PYTHONDONTWRITEBYTECODE="1"),
                capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("uv run arb_scanner.py", run.stderr)
        self.assertIn("pip install 'rich>=13'", run.stderr)


if __name__ == "__main__":
    unittest.main()
