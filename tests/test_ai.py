import subprocess
import sys
import unittest
from pathlib import Path


class TestStartupImports(unittest.TestCase):
    def test_importing_main_window_does_not_load_openai(self):
        project_root = Path(__file__).resolve().parents[1]
        code = "import sys; import checkpause.gui.main_window; assert 'openai' not in sys.modules"
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=project_root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
