#!/usr/bin/env python3
"""Tests for the watchdog's launchd install, seen through a fake launchctl: the old-prefix job retired first, a refusal
that writes no plist while that job stays loaded, then its plist and its exit, with no plist left, on a reason from
shared's reinstall. Shared's own steps are proved in zone/tests/test_launchd.py."""

import contextlib
import io
import os
from pathlib import Path
import plistlib
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

import pytest


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
sys.path.insert(0, str(SETUP["SCRIPT"].parents[1] / "share"))
from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX

LABEL = f"{LABEL_PREFIX}.codeteam-watchdog"
OLD_LABEL = f"{OLD_LABEL_PREFIX}.codeteam-watchdog"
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
                                                     poll_s=0.5, retry_s=1.5)
        self.assertEqual(reason, "distinctive failure")
        reinstall.assert_called_once_with(LABEL, plist, 1234, run=fake.run, sleep=fake.sleep,
                                          poll_s=0.5, retry_s=1.5)

    def test_retire_old_label_forwards_arguments_and_returns_result(self):
        fake = SETUP["FakeLaunchctl"]()
        agents = Path("/tmp/watchdog-test-agents")
        retire = SETUP["module"]("launchd_retire_old_label")
        with patch.object(self.watchdog.codeteam_launchd, "retire_old_label", return_value=False) as shared:
            retired = retire.launchd_retire_old_label(LABEL, agents, 1234, run=fake.run, sleep=fake.sleep)
        self.assertIs(retired, False)
        shared.assert_called_once_with(LABEL, agents, 1234, run=fake.run, sleep=fake.sleep)


RETIRED = ["bootout", "print", "bootout", "print", "bootout", "print"]
RETIRE_TARGETS = [f"gui/1234/{OLD_LABEL}", f"gui/1234/{OLD_LABEL}", f"gui/1234/{LABEL}"]
NEW_PLIST_BYTES = b"running job plist, not to be touched"


@pytest.mark.parametrize(
    "answers,fails,printed,steps,targets,sleeps,old_plist_exists,new_plist_before,new_plist_exists,agents_exist",
    [
        pytest.param(dict(prints=[113]), False, [f"installed {LABEL}"], RETIRED + ["bootstrap"], RETIRE_TARGETS,
                     [], False, None, True, True, id="unloaded"),
        pytest.param(dict(prints=[113]), False, [f"installed {LABEL}"], RETIRED + ["bootstrap"], RETIRE_TARGETS,
                     [], False, None, True, False, id="missing-launchagents"),
        pytest.param(dict(bootstraps=[(5, ERROR), (5, ERROR)]), True, [LABEL, ERROR],
                     RETIRED + ["bootstrap", "bootstrap"], RETIRE_TARGETS, None, False, None, False, True,
                     id="bootstrap-fails-twice"),
        pytest.param(dict(prints=[113]), False, [f"installed {LABEL}"], RETIRED + ["bootstrap"], RETIRE_TARGETS,
                     [], True, None, True, True, id="old-plist-removed"),
        pytest.param(dict(prints=[0]), True, [LABEL, "still loaded"], ["bootout", "print"],
                     [f"gui/1234/{OLD_LABEL}"], [], True, None, False, True, id="old-still-loaded"),
        pytest.param(dict(prints=[0]), True, [LABEL, "still loaded"], ["bootout", "print"],
                     [f"gui/1234/{OLD_LABEL}"], [], True, NEW_PLIST_BYTES, True, True, id="refused-keeps-new-plist"),
    ],
)
def test_install(answers, fails, printed, steps, targets, sleeps, old_plist_exists, new_plist_before,
                 new_plist_exists, agents_exist, watchdog_install_tmp_path):
    tmp_path = watchdog_install_tmp_path
    watchdog, _ = SETUP["load_watchdog"]()
    install_module = SETUP["module"]("install")
    real_home = str(Path.home())
    root = tmp_path / "checkout"
    fake, output = SETUP["FakeLaunchctl"](**answers), io.StringIO()
    agents = tmp_path / "Library" / "LaunchAgents"
    if agents_exist:
        agents.mkdir(parents=True)
    old_plist = agents / f"{OLD_LABEL}.plist"
    if old_plist_exists:
        old_plist.write_text("old job")
    plist = agents / f"{LABEL}.plist"
    if new_plist_before is not None:
        plist.write_bytes(new_plist_before)
    install_error = None
    with (patch.object(Path, "home", return_value=tmp_path),
          patch.dict(os.environ, {"HOME": str(tmp_path)}),
          patch.object(install_module, "ROOT", root),
          patch.object(install_module, "BIN", root / "bin"),
          patch("os.getuid", return_value=1234),
          patch("subprocess.run", side_effect=fake.run),
          patch("time.sleep", side_effect=fake.sleep),
          contextlib.redirect_stdout(output), contextlib.redirect_stderr(output)):
        try:
            watchdog.install()
            exited = None
        except SystemExit as raised:
            exited = raised.code
        except OSError as raised:
            install_error = raised
            exited = None
    assert install_error is None, f"install raised {install_error!r}"
    assert [argv[1] for argv, _ in fake.calls] == steps
    assert [argv[2] for argv, _ in fake.calls if argv[1] == "bootout"] == targets
    assert not old_plist.exists()
    assert (exited not in (None, 0)) == fails
    for token in printed:
        assert token in output.getvalue()
    if sleeps is not None:
        assert fake.sleeps == sleeps
    assert plist.is_file() == new_plist_exists
    assert (root / "run").is_dir() == (steps[-1] == "bootstrap")
    if new_plist_before is not None:
        assert plist.read_bytes() == new_plist_before
    elif new_plist_exists:
        values = plistlib.loads(plist.read_bytes())
        assert values["Label"] == LABEL
        assert "~" not in str(values)
        assert real_home not in str(values)
        assert values["ProgramArguments"] == [str(root / "bin" / "codeteam-watchdog")]
        assert values["StandardOutPath"] == str(root / "run" / "watchdog.log")
        assert values["StandardErrorPath"] == str(root / "run" / "watchdog.log")


if __name__ == "__main__":
    unittest.main()
