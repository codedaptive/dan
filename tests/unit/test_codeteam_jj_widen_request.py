import importlib
import posixpath
from pathlib import Path, PurePosixPath
import subprocess
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(posixpath.normpath(__file__)).parents[2]
FOLDER = Path("/virtual/request-42")
MANIFEST = "/virtual/team.toml"


class VirtualPath(PurePosixPath):
    """A path whose resolve is lexical and whose only directory is FOLDER/.jj, so the module's path checks (resolve,
    is_dir) touch no file system."""

    def resolve(self):
        return VirtualPath(posixpath.normpath(self))

    def is_dir(self):
        return self == VirtualPath(FOLDER) / ".jj"


@pytest.fixture
def widen_module(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    monkeypatch.delitem(sys.modules, "codeteam_jj_widen_request", raising=False)
    module = importlib.import_module("codeteam_jj_widen_request")
    monkeypatch.setattr(module, "Path", VirtualPath)
    return module


@pytest.mark.parametrize("environ", [
    {},
    {"CODETEAM_MANIFEST": ""},
    {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_LANDING": "1"},
    {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": "ticket"},
], ids=["missing-manifest", "empty-manifest", "landing", "build-ticket"])
def test_skip_environments_do_not_run(widen_module, environ):
    calls = []
    assert widen_module.jj_widen_request(FOLDER, environ, run=lambda *a, **kw: calls.append((a, kw))) is None
    assert calls == []


def test_non_jj_folder_does_not_run(widen_module):
    calls = []
    assert widen_module.jj_widen_request(Path("/virtual/other"), {"CODETEAM_MANIFEST": MANIFEST},
                                    run=lambda *a, **kw: calls.append((a, kw))) is None
    assert calls == []


def test_invokes_land_with_exact_arguments_and_copied_environment(widen_module):
    calls = []
    environ = {"CODETEAM_MANIFEST": MANIFEST, "EXAMPLE": "value"}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    assert widen_module.jj_widen_request(FOLDER, environ, run=run) is None
    assert calls == [([str(ROOT / "bin" / "codeteam-land"), MANIFEST, "folder-widen", "request-42",
                       "--tree", str(FOLDER)],
                      {"capture_output": True, "text": True, "timeout": 60, "env": environ})]
    assert calls[0][1]["env"] is not environ


def test_default_runner_is_subprocess_run(widen_module, monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: calls.append((a, kw)) or
                        SimpleNamespace(returncode=0, stdout="", stderr=""))
    assert widen_module.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}) is None
    assert len(calls) == 1


def test_stdout_is_printed_when_present(widen_module, capsys):
    result = SimpleNamespace(returncode=0, stdout="folder widened\n", stderr="")
    assert widen_module.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}, run=lambda *a, **kw: result) is None
    captured = capsys.readouterr()
    assert captured.out == "folder widened\n"
    assert captured.err == ""


def test_failure_reports_exit_and_last_stderr_line(widen_module, capsys):
    result = SimpleNamespace(returncode=7, stdout="", stderr="first line\nlast failure\n")
    assert widen_module.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}, run=lambda *a, **kw: result) is None
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("zone-tool: request folder not widened")
    assert "7" in lines[0]
    assert "last failure" in lines[0]
    assert "first line" not in lines[0]


@pytest.mark.parametrize("error, detail", [
    (subprocess.TimeoutExpired(["codeteam-land"], 60), "60"),
    (OSError("cannot start child"), "cannot start child"),
], ids=["timeout", "os-error"])
def test_run_errors_are_reported_without_raising(widen_module, capsys, error, detail):
    def run(*args, **kwargs):
        raise error

    assert widen_module.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}, run=run) is None
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("zone-tool: request folder not widened")
    assert detail in lines[0]


def test_skipped_when_jj_directory_missing(widen_module):
    assert widen_module._skipped(Path("/virtual/other"), {"CODETEAM_MANIFEST": MANIFEST}) is True


def test_skipped_when_manifest_missing(widen_module):
    assert widen_module._skipped(FOLDER, {}) is True


def test_skipped_when_manifest_empty(widen_module):
    assert widen_module._skipped(FOLDER, {"CODETEAM_MANIFEST": ""}) is True


def test_skipped_when_landing_is_one(widen_module):
    assert widen_module._skipped(FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_LANDING": "1"}) is True


def test_skipped_when_build_ticket_present_even_if_empty(widen_module):
    assert widen_module._skipped(FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": ""}) is True


def test_not_skipped_with_manifest_and_jj_directory(widen_module):
    assert widen_module._skipped(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}) is False


def test_not_skipped_when_landing_is_zero(widen_module):
    assert widen_module._skipped(FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_LANDING": "0"}) is False


def test_report_failure_uses_last_nonblank_stderr_line(widen_module, capsys):
    result = SimpleNamespace(returncode=7, stderr="first line\nlast failure\n  \n")
    assert widen_module._report_failure(result) is None
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "zone-tool: request folder not widened: exit 7: last failure\n"


def test_report_failure_with_empty_stderr(widen_module, capsys):
    result = SimpleNamespace(returncode=3, stderr="")
    assert widen_module._report_failure(result) is None
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "zone-tool: request folder not widened: exit 3\n"


def test_report_failure_with_blank_stderr_lines(widen_module, capsys):
    result = SimpleNamespace(returncode=3, stderr="  \n\n")
    assert widen_module._report_failure(result) is None
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "zone-tool: request folder not widened: exit 3\n"
