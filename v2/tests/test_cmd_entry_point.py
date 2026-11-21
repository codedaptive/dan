"""codeteam v2 tests: bin/codeteam2 run as a real process."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from conftest import integration_only  # noqa: E402


class EntryPointTests(unittest.TestCase):
    # integration: runs bin/codeteam2 as a real process
    @integration_only
    def test_plugin_exit_status_reaches_the_shell(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            manifest = root / "broken.toml"
            manifest.write_text('product = "alpha"\n')  # Missing required repo and base.
            cfg = root / "cfg"
            cfg.mkdir()
            (cfg / "teams.toml").write_text(f'[[team]]\nmanifest = "{manifest}"\nautostart = true\n')
            env = dict(os.environ, HOME=str(root), HERDR_PLUGIN_CONFIG_DIR=str(cfg),
                       HERDR_PLUGIN_STATE_DIR=str(root / "state"), HERDR_SESSION="",
                       HERDR_SOCKET_PATH=str(root / "sessions" / "codeteam" / "herdr.sock"),
                       CODETEAM_HERDR_BIN="/usr/bin/false", HERDR_BIN_PATH="/usr/bin/false")
            exe = Path(__file__).resolve().parent.parent / "bin" / "codeteam2"
            result = subprocess.run([sys.executable, str(exe), "plugin", "startup"], env=env,
                                    capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    # integration: probes /usr/bin/python3 and, when it is pre-3.11, runs bin/codeteam2 as a real process
    @integration_only
    def test_runs_as_codeteam2_under_an_old_python(self):
        """With macOS's python3 (3.9) first on PATH, codeteam2 must re-run itself under a current Python,
        not end up running v1 (restart test, 2026-10-26)."""
        import os
        import subprocess
        old = "/usr/bin/python3"
        if not Path(old).exists() or subprocess.run([old, "-c", "import sys; sys.exit(sys.version_info >= (3, 11))"]).returncode:
            self.skipTest("no pre-3.11 python3 at /usr/bin")
        exe = Path(__file__).resolve().parent.parent / "bin" / "codeteam2"
        r = subprocess.run([str(exe), "--help"], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, PATH="/usr/bin:/bin:/usr/sbin:/sbin"))
        self.assertIn("usage: codeteam2", r.stdout + r.stderr)
