"""Tests for launching the herdr server without contacting launchd or herdr.

Over 300 lines: TestHerdrLaunchd's fake launchctl setup is shared by its own tests and by test_ensure_server_launch,
so they stay in one file."""
import fcntl
import importlib
import json
import os
import plistlib
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import call, patch

import pytest
from dan.model.errors import HerdrError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import integration_only  # noqa: E402
from codeteam2 import herdr  # noqa: E402

herdr_ensure_server = importlib.import_module("codeteam2.herdr.herdr_ensure_server")


class FakeCommands:
    def __init__(self, statuses=(), print_stdout="", loaded_after_bootout=0, bootstrap_returncodes=(),
                 bootstrap_stderr=None):
        self.bootstrap_stderr = bootstrap_stderr
        self.statuses = deque(statuses)
        self.print_stdout = print_stdout
        self.print_responses = deque()
        self.process_info = {}
        self.loaded_after_bootout = loaded_after_bootout
        self.remaining_loaded = {}
        self.print_stdout_by_target = {}
        self.bootout_returncodes = {}
        self.loaded_after_failed_bootout = set()
        self.plist_exists_at_bootout = {}
        self.bootstrap_returncodes = deque(bootstrap_returncodes)
        self.bootstrap_attempts = 0
        self.calls = []
        self.print_kwargs = []
        self.bootout_kwargs = []
        self.bootstrap_kwargs = []
        self.events = []
        self.status_called = threading.Event()
        self.running = threading.Event()

    def __call__(self, argv, **kwargs):
        self.calls.append(list(argv))
        self.events.append(list(argv))
        if argv == [herdr.HERDR_BIN, "status", "server"]:
            self.status_called.set()
            running = self.statuses.popleft() if self.statuses else self.running.is_set()
            return subprocess.CompletedProcess(argv, 0, "status: running" if running else "status: stopped", "")
        if argv == [herdr.HERDR_BIN, "agent", "get", "agent-one"]:
            return subprocess.CompletedProcess(argv, 0, json.dumps({"result": {"agent": {"pane_id": "w1:p1"}}}).encode(), b"")
        if argv == [herdr.HERDR_BIN, "pane", "process-info", "--pane", "w1:p1"]:
            return subprocess.CompletedProcess(argv, 0, json.dumps({"result": {"process_info": self.process_info}}).encode(), b"")
        if argv[:2] == ["launchctl", "print"]:
            self.print_kwargs.append(kwargs)
            target = argv[2]
            if target in self.remaining_loaded:
                if self.remaining_loaded[target] == 0:
                    return subprocess.CompletedProcess(argv, 113, "", "Could not find service")
                self.remaining_loaded[target] -= 1
            stdout = self.print_stdout_by_target.get(target, self.print_stdout)
            if self.print_responses:
                stdout = self.print_responses.popleft()
            return subprocess.CompletedProcess(argv, 0, stdout, "")
        if argv[:2] == ["launchctl", "bootout"]:
            self.bootout_kwargs.append(kwargs)
            target = argv[2]
            self.plist_exists_at_bootout[target] = (
                herdr_ensure_server.LAUNCHD_DIR / f"{target.rsplit('/', 1)[-1]}.plist"
            ).exists()
            rc = self.bootout_returncodes.get(target, 0)
            self.remaining_loaded[target] = self.loaded_after_bootout if rc == 0 and "com.codeteam." in target else 0
            if rc and target in self.loaded_after_failed_bootout:
                self.remaining_loaded[target] = 1
            return subprocess.CompletedProcess(argv, rc, "", "Boot-out failed: 3: No such process" if rc else "")
        if argv[:2] == ["launchctl", "bootstrap"]:
            self.bootstrap_kwargs.append(kwargs)
            self.bootstrap_attempts += 1
            rc = self.bootstrap_returncodes.popleft() if self.bootstrap_returncodes else 0
            if rc == 0:
                self.remaining_loaded.clear()
            stderr = self.bootstrap_stderr
            if stderr is None:
                stderr = f" bootstrap failure {self.bootstrap_attempts} \n"
            return subprocess.CompletedProcess(argv, rc, "", stderr)
        raise AssertionError(f"unexpected subprocess: {argv!r}")

    @property
    def launchctl_calls(self):
        return [argv for argv in self.calls if argv[0] == "launchctl"]


class TestHerdrLaunchd(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.launchd_dir = Path(self.temp.name) / "nested" / "launchd"
        self.label = "com.codeteam.codeteam2.herdr.a_5fb"
        self.old_label = "com.bob.codeteam2.herdr.a_5fb"
        self.target = f"gui/{os.getuid()}/{self.label}"
        self.old_target = f"gui/{os.getuid()}/{self.old_label}"
        self.plist = self.launchd_dir / f"{self.label}.plist"
        self.old_plist = self.launchd_dir / f"{self.old_label}.plist"
        self.commands = FakeCommands()
        self.addCleanup(patch.stopall)
        patch("codeteam2.herdr.herdr_ensure_server.LAUNCHD_DIR", self.launchd_dir, create=True).start()
        patch.object(herdr_ensure_server.subprocess, "run", side_effect=self.commands).start()
        patch.object(herdr_ensure_server.subprocess, "Popen",
                     side_effect=AssertionError("Popen must not be called")).start()
        self.sleep = patch.object(herdr_ensure_server.time, "sleep").start()
        self.sleep.side_effect = lambda seconds: self.commands.events.append(call(seconds))
        patch.dict(os.environ, {"HERDR_SOCKET_PATH": "/tmp/must-not-leak"}).start()
        self.client = herdr.Herdr("a_b")

    def assert_launch(self, logfile):
        self.commands.statuses.extend([False, False, True])
        self.assertTrue(self.client.ensure_server(logfile=logfile))
        self.assertEqual(self.commands.launchctl_calls, [
            ["launchctl", "print", self.target],
            ["launchctl", "print", self.target],
            ["launchctl", "bootout", self.target],
            ["launchctl", "print", self.target],
            ["launchctl", "print", self.old_target],
            ["launchctl", "bootout", self.old_target],
            ["launchctl", "print", self.old_target],
            ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)],
        ])
        with self.plist.open("rb") as stream:
            config = plistlib.load(stream)
        self.assertEqual(config["Label"], self.label)
        self.assertEqual(config["ProgramArguments"], [herdr.HERDR_BIN, "server", "--session", "a_b"])
        env = config["EnvironmentVariables"]
        self.assertEqual(env["HERDR_SESSION"], "a_b")
        self.assertFalse("HERDR_SOCKET_PATH" in env, "HERDR_SOCKET_PATH set")
        self.assertTrue(env["PATH"].startswith(f"/opt/homebrew/bin:{os.path.expanduser('~/.local/bin')}:"))
        self.assertEqual(config["StandardInPath"], "/dev/null")
        self.assertEqual(config["StandardOutPath"], logfile or "/dev/null")
        self.assertEqual(config["StandardErrorPath"], logfile or "/dev/null")
        self.assertEqual(config["WorkingDirectory"], str(Path.home()))
        self.assertIs(config["RunAtLoad"], True)
        self.assertEqual(config["ProcessType"], "Interactive")
        self.assertFalse("KeepAlive" in config, "KeepAlive set")
        self.sleep.assert_called_once_with(0.2)

    def test_plist_permissions_ignore_umask(self):
        self.commands.statuses.extend([False, False, True])
        previous_umask = os.umask(0o022)
        try:
            self.assertTrue(self.client.ensure_server())
        finally:
            os.umask(previous_umask)
        self.assertEqual(stat.S_IMODE(self.plist.stat().st_mode), 0o600)

    def test_existing_launchd_directory_is_private(self):
        self.launchd_dir.mkdir(parents=True, mode=0o755)
        self.launchd_dir.chmod(0o755)
        self.commands.statuses.extend([False, False, True])
        self.assertTrue(self.client.ensure_server())
        self.assertEqual(stat.S_IMODE(self.launchd_dir.stat().st_mode), 0o700)

    def test_working_directory_uses_home_at_call_time(self):
        self.commands.statuses.extend([False, False, True])
        home = Path(self.temp.name) / "changed-home"
        with patch.object(herdr_ensure_server.Path, "home", return_value=home):
            self.assertTrue(self.client.ensure_server())
        with self.plist.open("rb") as stream:
            config = plistlib.load(stream)
        self.assertEqual(config["WorkingDirectory"], str(home))

    def test_launch_succeeds_when_getcwd_fails(self):
        self.commands.statuses.extend([False, False, True])
        with patch.object(herdr_ensure_server.os, "getcwd", side_effect=FileNotFoundError("cwd removed")) as getcwd:
            try:
                started = self.client.ensure_server()
            except FileNotFoundError:
                self.fail("ensure_server must not need the caller's working directory")
        self.assertTrue(started)
        getcwd.assert_not_called()
        self.assertIn(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)],
                      self.commands.launchctl_calls)

    def test_already_running_skips_launchctl(self):
        self.commands.statuses.append(True)
        self.assertFalse(self.client.ensure_server())
        self.assertEqual(self.commands.launchctl_calls, [])
        self.sleep.assert_not_called()

    def test_leftover_job_with_pid_is_allowed_to_start(self):
        self.commands.statuses.extend([False, False, False, True])
        self.commands.print_stdout = "state = running\n    pid = 4242\n"
        self.assertTrue(self.client.ensure_server())
        self.assertEqual(self.commands.launchctl_calls, [["launchctl", "print", self.target]])
        self.assertEqual(self.sleep.call_args_list, [call(0.2), call(0.2)])

    def test_bootout_waits_until_unloaded_then_bootstraps(self):
        self.commands.statuses.extend([False, False, True])
        results = iter([False, False, True])
        wait_event = ("wait_for_bootout", self.target)

        def wait_for_bootout(target):
            self.commands.events.append(("wait_for_bootout", target))
            return True if target == self.old_target else next(results)

        with patch.object(type(herdr_ensure_server.launchctl()), "wait_for_bootout",
                          side_effect=wait_for_bootout) as wait:
            self.assertTrue(self.client.ensure_server())
        self.assertEqual(wait.call_args_list, [call(self.target)] * 3 + [call(self.old_target)])
        bootstrap = ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)]
        self.assertEqual(self.commands.launchctl_calls.count(bootstrap), 1)
        self.assertEqual(self.commands.events.count(wait_event), 3)
        self.assertGreater(self.commands.events.index(bootstrap),
                           max(i for i, event in enumerate(self.commands.events)
                               if event in (wait_event, ("wait_for_bootout", self.old_target))))

    def test_bootstrap_retry_succeeds(self):
        self.commands.bootstrap_returncodes.extend([5, 0])
        self.commands.statuses.extend([False, False, True])
        try:
            started = self.client.ensure_server()
        except HerdrError:
            started = False
        bootstrap = ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)]
        self.assertEqual(self.commands.launchctl_calls.count(bootstrap), 2)
        self.assertTrue(started)
        self.assertEqual(self.sleep.call_args_list, [call(2.0), call(0.2)])
        first = self.commands.events.index(bootstrap)
        self.assertEqual(self.commands.events[first:first + 5], [
            bootstrap, call(2.0), bootstrap, call(0.2), [herdr.HERDR_BIN, "status", "server"],
        ])

    def test_bootstrap_retry_failure_reports_second_stderr(self):
        self.commands.bootstrap_returncodes.extend([5, 7])
        with self.assertRaises(HerdrError) as raised:
            self.client.ensure_server()
        self.assertEqual(raised.exception.message, "bootstrap failure 2")
        self.assertEqual(raised.exception.code, "server_start")
        self.assertEqual(self.commands.launchctl_calls.count(
            ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)]), 2)
        self.assertEqual(self.sleep.call_args_list, [call(2.0)])
        self.assertEqual(self.commands.calls.count([herdr.HERDR_BIN, "status", "server"]), 2)

    def test_bootstrap_retry_failure_with_empty_stderr_stops_before_readiness(self):
        self.commands.bootstrap_returncodes.extend([5, 7])
        self.commands.bootstrap_stderr = " \n\t"
        self.commands.statuses.extend([False, False, True])
        with self.assertRaises(HerdrError) as raised:
            self.client.ensure_server()
        self.assertEqual(raised.exception.code, "server_start")
        self.assertEqual(raised.exception.message, "")
        self.assertEqual(self.commands.launchctl_calls.count(
            ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)]), 2)
        self.assertEqual(self.sleep.call_args_list, [call(2.0)])
        self.assertEqual(self.commands.calls.count([herdr.HERDR_BIN, "status", "server"]), 2)

    def test_timeout_after_fifty_polls(self):
        with self.assertRaises(HerdrError) as raised:
            self.client.ensure_server()
        self.assertEqual(raised.exception.code, "server_start")
        self.assertEqual(self.sleep.call_args_list, [call(0.2)] * 50)
        self.assertEqual(self.commands.calls.count([herdr.HERDR_BIN, "status", "server"]), 52)
        self.assertEqual(self.commands.launchctl_calls[-1],
                         ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(self.plist)])

    # integration: a real thread on a real flock, judged by timed joins on the real clock
    @integration_only
    def test_rechecks_status_after_waiting_for_lock(self):
        self.launchd_dir.mkdir(parents=True)
        result = []
        errors = []

        def ensure():
            try:
                result.append(self.client.ensure_server())
            except Exception as exc:
                errors.append(exc)

        with (self.launchd_dir / f"{self.label}.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            thread = threading.Thread(target=ensure)
            thread.start()
            try:
                self.assertTrue(self.commands.status_called.wait(1), "initial status was not checked")
                thread.join(0.2)
                self.assertTrue(thread.is_alive(), f"did not wait for lock: {errors!r}")
                self.assertEqual(self.commands.launchctl_calls, [])
                self.commands.running.set()
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
                thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(result, [False])
        self.assertEqual(self.commands.launchctl_calls, [])


@pytest.fixture
def launchd_case():
    case = TestHerdrLaunchd("runTest")
    case.setUp()
    try:
        yield case
    finally:
        case.doCleanups()


@pytest.mark.parametrize("scenario", ["restart", "unknown-owner", "old-unknown-owner"])
def test_restart_after_exit_bootstraps_again(launchd_case, scenario):
    case = launchd_case
    case.commands.statuses.extend([False, False, True, False, False, True])
    case.commands.print_stdout = "state = not running\n"
    logs = []
    case.client.log = logs.append
    printed = ["launchctl", "print", case.target]
    old_printed = ["launchctl", "print", case.old_target]
    if scenario != "restart":
        if scenario == "unknown-owner":
            case.commands.print_responses.extend(["state = not running\n", "state = running\n    pid = 4343\n"])
            pid = 4343
        else:
            case.launchd_dir.mkdir(parents=True)
            case.old_plist.write_text("old plist")
            case.commands.print_stdout_by_target[case.old_target] = "state = running\n    pid = 4545\n"
            pid = 4545
        error = None
        try:
            case.client.ensure_server()
        except HerdrError as exc:
            error = exc
        assert case.commands.launchctl_calls == [printed, printed] + (
            [["launchctl", "bootout", case.target], printed, old_printed] if pid == 4545 else []
        )
        assert error is not None
        assert error.code == "server_start"
        assert f"unknown owner: {pid}" in error.message
        if pid == 4343:
            assert any("unknown owner: 4343" in line for line in logs)
        else:
            assert case.old_plist.exists()
    else:
        assert case.client.ensure_server()
        assert case.client.ensure_server()
        one_launch = [printed, printed, ["launchctl", "bootout", case.target], printed,
                      old_printed, ["launchctl", "bootout", case.old_target], old_printed,
                      ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(case.plist)]]
        assert case.commands.launchctl_calls == one_launch * 2


@pytest.mark.parametrize("scenario", ["with-log", "without-log", "bootout-gone", "bootout-lingers",
                                      "old-plist-removed", "old-bootout-fails", "old-still-loaded"])
def test_ensure_server_launch(launchd_case, scenario):
    case = launchd_case
    if scenario in ("with-log", "without-log"):
        logfile = str(Path(case.temp.name) / "herdr.log") if scenario == "with-log" else None
        case.assert_launch(logfile)
        assert len(case.commands.bootout_kwargs) == 2
        assert all(kwargs.get("timeout") is None for kwargs in case.commands.bootout_kwargs)
        assert len(case.commands.bootstrap_kwargs) == 1
        assert case.commands.bootstrap_kwargs[0].get("timeout") is None
        return
    lingering = scenario == "bootout-lingers"
    still_loaded = scenario == "old-still-loaded"
    old_failure = scenario in ("old-bootout-fails", "old-still-loaded")
    if scenario in ("old-plist-removed", "old-bootout-fails", "old-still-loaded"):
        case.launchd_dir.mkdir(parents=True)
        case.old_plist.write_text("old plist")
    if old_failure:
        case.commands.bootout_returncodes[case.old_target] = 3
    if still_loaded:
        case.commands.loaded_after_failed_bootout.add(case.old_target)
    case.commands.loaded_after_bootout = 3 if lingering else 0
    case.commands.statuses.extend([False, False, True])
    error = None
    try:
        started = case.client.ensure_server()
    except HerdrError as exc:
        error = exc
        started = False
    printed = ["launchctl", "print", case.target]
    old_printed = ["launchctl", "print", case.old_target]
    bootstrap = ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(case.plist)]
    assert case.commands.launchctl_calls == [printed, printed, ["launchctl", "bootout", case.target],
                                             *([printed] * (4 if lingering else 1)), old_printed,
                                             ["launchctl", "bootout", case.old_target], old_printed,
                                             *([] if still_loaded else [bootstrap])]
    if scenario in ("old-plist-removed", "old-bootout-fails", "old-still-loaded"):
        assert case.commands.plist_exists_at_bootout[case.old_target] is True
        assert not case.old_plist.exists()
    if still_loaded:
        assert error is not None
        assert error.code == "server_start"
        assert case.old_target in error.message
        assert "still loaded" in error.message
        return
    assert error is None
    assert started is True
    if scenario in ("old-plist-removed", "old-bootout-fails"):
        with case.plist.open("rb") as stream:
            assert plistlib.load(stream)["Label"] == "com.codeteam.codeteam2.herdr.a_5fb"
    assert case.sleep.call_args_list == [call(0.2)] * (4 if lingering else 1)
    if lingering:
        new_bootout = ["launchctl", "bootout", case.target]
        start = case.commands.events.index(new_bootout) + 1
        assert case.commands.events[start:start + 8] == [printed, call(0.2), printed, call(0.2),
                                                         printed, call(0.2), printed, old_printed]
    elif not old_failure:
        assert case.commands.print_kwargs == [{"capture_output": True, "text": True}] * 5

