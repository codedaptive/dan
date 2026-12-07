import posixpath
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import codeteam_jj
import codeteam_jj_widen_request as widen

FOLDER = Path("/virtual/request-42")
MANIFEST = "/virtual/team.toml"
LAND = str(Path(posixpath.normpath(widen.__file__)).parents[1] / "bin" / "codeteam-land")

pytestmark = pytest.mark.usefixtures("virtual_paths")


@pytest.fixture(autouse=True)
def widen_needed(monkeypatch):
    fake = Mock(return_value=True)
    monkeypatch.setattr(codeteam_jj, "widen_needed", fake)
    return fake


@pytest.mark.parametrize("root, environ, needed", [
    (FOLDER, {}, True),
    (FOLDER, {"CODETEAM_MANIFEST": ""}, True),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_LANDING": "1"}, True),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": "ticket"}, True),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": ""}, True),
    (Path("/virtual/other"), {"CODETEAM_MANIFEST": MANIFEST}, True),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST}, False),
], ids=["missing-manifest", "empty-manifest", "landing", "build-ticket", "empty-build-ticket", "non-jj-folder",
        "jj-record-unchanged"])
def test_skipped_roots_and_environments_do_not_run(root, environ, needed, widen_needed, finished):
    widen_needed.return_value = needed
    calls = []
    assert widen.jj_widen_request(root, environ, run=lambda *a, **kw: calls.append((a, kw)) or finished()) is None
    assert calls == []
    if not needed:
        widen_needed.assert_called_once_with(FOLDER)


@pytest.mark.parametrize("extra, stdout, home_call", [
    pytest.param({"EXAMPLE": "value"}, "", None, id="copied-environment"),
    pytest.param({"CODETEAM_LANDING": "0"}, "folder widened\n", None, id="landing-zero-stdout-printed"),
    pytest.param({}, "", 0, id="home-manifest-check"),
    pytest.param({}, "", 1, id="home-manifest-widen"),
])
def test_invokes_land_with_exact_arguments_and_copied_environment(capsys, finished, extra, stdout, home_call, tmp_path, monkeypatch):
    calls = []
    root = FOLDER
    environ = {"CODETEAM_MANIFEST": MANIFEST, **extra}
    if home_call is not None:
        monkeypatch.undo()
        monkeypatch.setenv("HOME", str(tmp_path))
        manifest = tmp_path / "m" / "team.toml"
        manifest.parent.mkdir()
        manifest.write_text("")
        root = tmp_path / "team" / "wo" / "z" / "request-42"
        (root / ".jj").mkdir(parents=True)
        record = tmp_path / "team" / "land" / "wo" / "request-42.json"
        record.parent.mkdir(parents=True)
        record.write_text("invalid json")
        environ = {"CODETEAM_MANIFEST": "~/m/team.toml"}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished(returncode=1) if "--check" in argv else finished(stdout=stdout)

    assert widen.jj_widen_request(root, environ, run=run) is None
    if home_call is not None:
        assert len(calls) == 2
        assert calls[home_call][0][1] == str(manifest)
        return
    assert calls == [
        ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER), "--check"],
         {"capture_output": True, "text": True, "env": environ}),
        ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER)],
         {"capture_output": True, "text": True, "env": environ}),
    ]
    assert all(call[1]["env"] is not environ for call in calls)
    assert capsys.readouterr() == (stdout, "")


@pytest.mark.parametrize("outcome, should_widen", [
    pytest.param(0, False, id="nothing-missing"),
    pytest.param(1, True, id="paths-missing"),
    pytest.param(2, True, id="check-failed"),
    pytest.param(OSError("cannot start check"), True, id="check-os-error"),
])
def test_jj_check_outcomes(capsys, monkeypatch, finished, outcome, should_widen):
    calls = []
    record = Mock()
    monkeypatch.setattr(widen, "_record_widen", record)
    environ = {"CODETEAM_MANIFEST": MANIFEST}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if "--check" in argv:
            if isinstance(outcome, OSError):
                raise outcome
            return finished(returncode=outcome, stdout="check output\n")
        return finished(stdout="folder widened\n")

    assert widen.jj_widen_request(FOLDER, environ, run=run) is None
    check = ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER), "--check"],
             {"capture_output": True, "text": True, "env": environ})
    widen_call = ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER)],
                  {"capture_output": True, "text": True, "env": environ})
    assert calls == ([check, widen_call] if should_widen else [check])
    assert all(call[1]["env"] is not environ for call in calls)
    assert capsys.readouterr() == ("folder widened\n" if should_widen else "", "")
    if not should_widen:
        record.assert_not_called()


def test_default_runner_is_subprocess_run(monkeypatch, finished):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished(returncode=1 if "--check" in argv else 0)

    monkeypatch.setattr(subprocess, "run", run)
    environ = {"CODETEAM_MANIFEST": MANIFEST}
    assert widen.jj_widen_request(FOLDER, environ) is None
    assert calls == [
        ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER), "--check"],
         {"capture_output": True, "text": True, "env": environ}),
        ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER)],
         {"capture_output": True, "text": True, "env": environ}),
    ]


@pytest.mark.parametrize("history, git_kind, should_run", [
    ("ccwuji", "touch", True), ("ccwuji", "mkdir", True), ("jj", "touch", False),
])
def test_git_request_folder_history(tmp_path, monkeypatch, finished, widen_needed, history, git_kind, should_run):
    monkeypatch.setattr(widen, "Path", Path)
    root = tmp_path / "request-42"
    root.mkdir()
    getattr(root / ".git", git_kind)()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished()

    widen.jj_widen_request(root, environ, run=run)
    assert calls == ([([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
                       {"capture_output": True, "text": True, "env": environ})] if should_run else [])
    widen_needed.assert_not_called()


@pytest.mark.parametrize("outcome, tail", [
    pytest.param(OSError("cannot start child"), "cannot start child", id="os-error"),
    pytest.param(SimpleNamespace(returncode=7, stdout="", stderr="first line\nlast failure\n  \n"),
                 "exit 7: last failure", id="last-nonblank"),
    pytest.param(SimpleNamespace(returncode=3, stdout="", stderr=""), "exit 3", id="empty"),
    pytest.param(SimpleNamespace(returncode=3, stdout="", stderr="  \n\n"), "exit 3", id="blank-lines"),
])
def test_failure_prints_one_stderr_line_without_raising(capsys, finished, outcome, tail):
    calls = []
    environ = {"CODETEAM_MANIFEST": MANIFEST}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if "--check" in argv:
            return finished(returncode=1)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    assert widen.jj_widen_request(FOLDER, environ, run=run) is None
    assert calls == [
        ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER), "--check"],
         {"capture_output": True, "text": True, "env": environ}),
        ([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER)],
         {"capture_output": True, "text": True, "env": environ}),
    ]
    captured = capsys.readouterr()
    assert captured.out == ""
    [line] = captured.err.splitlines()
    assert line.startswith("zone-tool: request folder not widened")
    assert line.endswith(tail)
