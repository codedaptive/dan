import posixpath
from pathlib import Path, PurePosixPath
import subprocess
from types import SimpleNamespace

import pytest

import codeteam_jj_widen_request as widen

FOLDER = Path("/virtual/request-42")
MANIFEST = "/virtual/team.toml"
LAND = str(Path(posixpath.normpath(widen.__file__)).parents[1] / "bin" / "codeteam-land")


class VirtualPath(PurePosixPath):
    """A path whose resolve is lexical and whose only directory is FOLDER/.jj, so the module's path checks (resolve,
    is_dir) touch no file system."""

    def resolve(self):
        return VirtualPath(posixpath.normpath(self))

    def is_dir(self):
        return self == VirtualPath(FOLDER) / ".jj"


@pytest.fixture(autouse=True)
def virtual_paths(monkeypatch):
    monkeypatch.setattr(widen, "Path", VirtualPath)


def finished(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


@pytest.mark.parametrize("root, environ", [
    (FOLDER, {}),
    (FOLDER, {"CODETEAM_MANIFEST": ""}),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_LANDING": "1"}),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": "ticket"}),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": ""}),
    (Path("/virtual/other"), {"CODETEAM_MANIFEST": MANIFEST}),
], ids=["missing-manifest", "empty-manifest", "landing", "build-ticket", "empty-build-ticket", "non-jj-folder"])
def test_skipped_roots_and_environments_do_not_run(root, environ):
    calls = []
    assert widen.jj_widen_request(root, environ, run=lambda *a, **kw: calls.append((a, kw))) is None
    assert calls == []


@pytest.mark.parametrize("extra, stdout", [({"EXAMPLE": "value"}, ""), ({"CODETEAM_LANDING": "0"}, "folder widened\n")],
                         ids=["copied-environment", "landing-zero-stdout-printed"])
def test_invokes_land_with_exact_arguments_and_copied_environment(capsys, extra, stdout):
    calls = []
    environ = {"CODETEAM_MANIFEST": MANIFEST, **extra}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished(stdout=stdout)

    assert widen.jj_widen_request(FOLDER, environ, run=run) is None
    assert calls == [([LAND, MANIFEST, "folder-widen", "request-42", "--tree", str(FOLDER)],
                      {"capture_output": True, "text": True, "timeout": 60, "env": environ})]
    assert calls[0][1]["env"] is not environ
    assert capsys.readouterr() == (stdout, "")


def test_default_runner_is_subprocess_run(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: calls.append((a, kw)) or finished())
    assert widen.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}) is None
    assert len(calls) == 1


@pytest.mark.parametrize("outcome, tail", [
    pytest.param(subprocess.TimeoutExpired(["codeteam-land"], 60), "after 60 seconds", id="timeout"),
    pytest.param(OSError("cannot start child"), "cannot start child", id="os-error"),
    pytest.param(finished(7, stderr="first line\nlast failure\n  \n"), "exit 7: last failure", id="last-nonblank"),
    pytest.param(finished(3), "exit 3", id="empty"),
    pytest.param(finished(3, stderr="  \n\n"), "exit 3", id="blank-lines"),
])
def test_failure_prints_one_stderr_line_without_raising(capsys, outcome, tail):
    def run(*args, **kwargs):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    assert widen.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}, run=run) is None
    captured = capsys.readouterr()
    assert captured.out == ""
    [line] = captured.err.splitlines()
    assert line.startswith("zone-tool: request folder not widened")
    assert line.endswith(tail)
