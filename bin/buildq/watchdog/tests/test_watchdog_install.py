#!/usr/bin/env python3
"""Unit tests for the watchdog's launchd install: `codeteam-watchdog install` writes the plist and reinstalls it
through share/codeteam_launchd.py, whose own steps zone/tests/test_launchd.py proves."""

import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
LABEL = "com.bob.codeteam-watchdog"
ERROR = "Bootstrap failed: 5: Input/output error"


class WatchdogInstallTests(unittest.TestCase):
    def setUp(self):
        self.watchdog, _ = SETUP["load_watchdog"]()

    def test_imports_launchd_from_own_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            share = Path(tmp) / "share"
            share.mkdir()
            (share / "codeteam_launchd.py").write_text("DECOY = True\n")
            cwd = os.getcwd()
            try:
                os.chdir(tmp)
                with (patch.dict(sys.modules), patch.object(sys, "path", list(sys.path)),
                      patch.object(sys, "path_importer_cache", {})):
                    sys.modules.pop("codeteam_launchd", None)
                    module, _ = SETUP["load_watchdog"]()
                    self.assertEqual(Path(module.codeteam_launchd.__file__).resolve(),
                                     SETUP["SCRIPT"].parents[1] / "share" / "codeteam_launchd.py")
                    self.assertFalse(hasattr(module.codeteam_launchd, "DECOY"))
            finally:
                os.chdir(cwd)

    def test_reinstall_forwards_arguments_and_returns_reason(self):
        fake = SETUP["FakeLaunchctl"]()
        plist = Path("/tmp/watchdog-test.plist")
        result = self.watchdog.codeteam_launchd.ReinstallResult(False, "distinctive failure")
        with patch.object(self.watchdog.codeteam_launchd, "reinstall", return_value=result) as reinstall:
            reason = self.watchdog.launchd_reinstall(LABEL, plist, 1234, run=fake.run, sleep=fake.sleep,
                                                     wait_s=3.0, poll_s=0.5, retry_s=1.5)
        self.assertEqual(reason, "distinctive failure")
        reinstall.assert_called_once_with(LABEL, plist, 1234, run=fake.run, sleep=fake.sleep,
                                          wait_s=3.0, poll_s=0.5, retry_s=1.5)

    def test_install(self):
        # Each row: launchctl's answers, then whether install exits nonzero, the tokens printed, the launchctl
        # steps in order (a run of polls counted as one print), and the sleeps taken (None: not checked).
        rows = {"unloaded-then-bootstrapped-prints-the-label": (
                    dict(prints=[113]), False, [f"installed {LABEL}"], ["bootout", "print", "bootstrap"], []),
                "bootstrap-fails-twice-exits-nonzero-with-launchctls-error": (
                    dict(bootstraps=[(5, ERROR), (5, ERROR)]), True, [LABEL, ERROR],
                    ["bootout", "print", "bootstrap", "bootstrap"], None),
                "still-loaded-exits-nonzero-without-bootstrap": (
                    dict(default_print=0), True, [LABEL, "still loaded"], ["bootout", "print"], None)}
        for name, (answers, fails, printed, steps, sleeps) in rows.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                fake, output, home = SETUP["FakeLaunchctl"](**answers), io.StringIO(), Path(tmp)
                (home / "Library" / "LaunchAgents").mkdir(parents=True)
                with (patch.object(Path, "home", return_value=home),
                      patch("os.getuid", return_value=1234),
                      patch("subprocess.run", side_effect=fake.run),
                      patch("time.sleep", side_effect=fake.sleep),
                      contextlib.redirect_stdout(output), contextlib.redirect_stderr(output)):
                    try:
                        self.watchdog.install()
                        exited = None
                    except SystemExit as raised:
                        exited = raised.code
                self.assertEqual(exited not in (None, 0), fails)
                for token in printed:
                    self.assertIn(token, output.getvalue())
                names = [argv[1] for argv, _ in fake.calls]
                self.assertEqual([n for i, n in enumerate(names) if not (n == "print" and names[i - 1] == "print")],
                                 steps)
                if sleeps is not None:
                    self.assertEqual(fake.sleeps, sleeps)
                self.assertTrue((home / "Library" / "LaunchAgents" / f"{LABEL}.plist").is_file())


if __name__ == "__main__":
    unittest.main()
