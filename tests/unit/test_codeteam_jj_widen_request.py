import json
import posixpath
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import codeteam_jj
import codeteam_jj_widen_request as widen
from dan.model.errors import JjError

FOLDER = Path("/virtual/request-42")
MANIFEST = "/virtual/team.toml"
LAND = str(Path(posixpath.normpath(widen.__file__)).parents[1] / "bin" / "codeteam-land")

@pytest.fixture(autouse=True)
def widen_needed(monkeypatch):
    fake = Mock(return_value=True)
    monkeypatch.setattr(codeteam_jj, "widen_needed", fake)
    return fake


@pytest.mark.parametrize("root, environ", [
    (FOLDER, {}),
    (FOLDER, {"CODETEAM_MANIFEST": ""}),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_LANDING": "1"}),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": "ticket"}),
    (FOLDER, {"CODETEAM_MANIFEST": MANIFEST, "CODETEAM_BUILDQ_TICKET": ""}),
    (Path("/virtual/other"), {"CODETEAM_MANIFEST": MANIFEST}),
], ids=["missing-manifest", "empty-manifest", "landing", "build-ticket", "empty-build-ticket", "non-jj-folder"])
def test_skipped_roots_and_environments_do_not_run(root, environ, finished):
    calls = []
    assert widen.jj_widen_request(root, environ, run=lambda *a, **kw: calls.append((a, kw)) or finished()) is None
    assert calls == []


@pytest.mark.parametrize("extra, stdout, home_call", [
    pytest.param({"EXAMPLE": "value"}, "", None, id="copied-environment"),
    pytest.param({"CODETEAM_LANDING": "0"}, "folder widened\n", None, id="landing-zero-stdout-printed"),
    pytest.param({}, "", 0, id="home-manifest-check"),
    pytest.param({}, "", 1, id="home-manifest-widen"),
])
def test_invokes_land_with_exact_arguments_and_copied_environment(capsys, finished, extra, stdout, home_call,
                                                                  ccwuji_request, tmp_path, monkeypatch):
    calls = []
    root, manifest = ccwuji_request
    environ = {"CODETEAM_MANIFEST": str(manifest), **extra}
    if home_call is not None:
        monkeypatch.setenv("HOME", str(tmp_path))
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
        ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root), "--check"],
         {"capture_output": True, "text": True, "env": environ}),
        ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
         {"stdout": subprocess.PIPE, "text": True, "env": environ}),
    ]
    assert all(call[1]["env"] is not environ for call in calls)
    assert capsys.readouterr() == (stdout, "")


@pytest.mark.parametrize("outcome, should_widen", [
    pytest.param(0, False, id="nothing-missing"),
    pytest.param(1, True, id="paths-missing"),
    pytest.param(2, True, id="check-failed"),
    pytest.param(OSError("cannot start check"), True, id="check-os-error"),
])
def test_check_outcomes(capsys, monkeypatch, finished, ccwuji_request, outcome, should_widen):
    calls = []
    record = Mock()
    monkeypatch.setattr(widen, "_record_widen", record)
    root, manifest = ccwuji_request
    environ = {"CODETEAM_MANIFEST": str(manifest)}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if "--check" in argv:
            if isinstance(outcome, OSError):
                raise outcome
            return finished(returncode=outcome, stdout="check output\n")
        return finished(stdout="folder widened\n")

    assert widen.jj_widen_request(root, environ, run=run) is None
    check = ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root), "--check"],
             {"capture_output": True, "text": True, "env": environ})
    widen_call = ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
                  {"stdout": subprocess.PIPE, "text": True, "env": environ})
    assert calls == ([check, widen_call] if should_widen else [check])
    assert all(call[1]["env"] is not environ for call in calls)
    assert capsys.readouterr() == ("folder widened\n" if should_widen else "", "")
    if not should_widen:
        record.assert_not_called()


def test_default_runner_is_subprocess_run(monkeypatch, finished, ccwuji_request):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished(returncode=1 if "--check" in argv else 0)

    monkeypatch.setattr(subprocess, "run", run)
    root, manifest = ccwuji_request
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    assert widen.jj_widen_request(root, environ) is None
    assert calls == [
        ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root), "--check"],
         {"capture_output": True, "text": True, "env": environ}),
        ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
         {"stdout": subprocess.PIPE, "text": True, "env": environ}),
    ]


@pytest.mark.parametrize("git_kind", ["touch", "mkdir"])
def test_git_request_folder_history(tmp_path, monkeypatch, finished, widen_needed, git_kind):
    root = tmp_path / "request-42"
    root.mkdir()
    getattr(root / ".git", git_kind)()
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished()

    widen.jj_widen_request(root, environ, run=run)
    assert calls == [([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
                      {"stdout": subprocess.PIPE, "text": True, "env": environ})]
    widen_needed.assert_not_called()


@pytest.mark.parametrize("initial, boundary, check_exit, merge_parents, expected_calls", [
    pytest.param("match", True, 1, False, [], id="matching-record"),
    pytest.param("missing", True, 1, False, ["check", "widen"], id="missing-record-boundary"),
    pytest.param("missing", False, 1, False, ["check", "widen"], id="missing-record-base"),
    pytest.param("own", True, 1, False, ["check", "widen"], id="own-files-changed"),
    pytest.param("manifest", True, 1, False, ["check", "widen"], id="manifest-changed"),
    pytest.param("commit", True, 1, False, ["check", "widen"], id="commit-changed"),
    pytest.param("own", True, 0, False, ["check"], id="check-nothing-missing"),
    pytest.param("missing", True, 1, True, ["check", "widen"], id="set-member-excludes-partner"),
])
def test_ccwuji_widen_record(initial, boundary, check_exit, merge_parents, expected_calls,
                             tmp_path, monkeypatch, finished, capsys):
    monkeypatch.undo()  # Restore the real paths and widen_needed, not this file's autouse fakes.
    root = tmp_path / "team" / "wo" / "zone" / "request-42"
    root.mkdir(parents=True)
    gitdir = tmp_path / "gitdirs" / "request-42"
    gitdir.mkdir(parents=True)
    (root / ".git").write_text("gitdir: ../../../../gitdirs/request-42\n")
    land_record = tmp_path / "team" / "land" / "wo" / "request-42.json"
    land_record.parent.mkdir(parents=True)
    land_record.write_text(json.dumps({"base": "base-id", **({"zone_boundary": "boundary-id"} if boundary else {}),
                                       **({"merge_parents": ["zone-commit", "partner-commit"]} if merge_parents else {})}))
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    record = gitdir / "codeteam-widen.json"
    now = {"own_files": ["a.py", "shared.py", "z.py"],
           "manifest": "35b2bb842e57be7c65ec27af28397957140e2f6730230375a72bd615bf474f0a",
           "commit": "1111111111111111111111111111111111111111"}
    previous = {
        "match": {"own_files": ["a.py", "shared.py", "z.py"],
                  "manifest": "35b2bb842e57be7c65ec27af28397957140e2f6730230375a72bd615bf474f0a",
                  "commit": "1111111111111111111111111111111111111111"},
        "own": {"own_files": ["a.py", "shared.py"],
                "manifest": "35b2bb842e57be7c65ec27af28397957140e2f6730230375a72bd615bf474f0a",
                "commit": "1111111111111111111111111111111111111111"},
        "manifest": {"own_files": ["a.py", "shared.py", "z.py"],
                     "manifest": "0000000000000000000000000000000000000000000000000000000000000000",
                     "commit": "1111111111111111111111111111111111111111"},
        "commit": {"own_files": ["a.py", "shared.py", "z.py"],
                   "manifest": "35b2bb842e57be7c65ec27af28397957140e2f6730230375a72bd615bf474f0a",
                   "commit": "2222222222222222222222222222222222222222"},
    }
    if initial != "missing":
        record.write_text(json.dumps(previous[initial]))
        before = record.stat().st_mtime_ns
    calls = []
    state = {"after_widen": False}

    def git_run(argv, **kwargs):
        if "rev-parse" in argv:
            return finished(stdout=("3333333333333333333333333333333333333333\n" if state["after_widen"]
                                    else "1111111111111111111111111111111111111111\n"))
        if argv[3:5] == ["merge-base", "HEAD"] and argv[5:] == ["refs/heads/zone/zone"]:
            return finished(stdout=("boundary-id" if boundary else "base-id") + "\n")
        if "log" in argv:
            revision = "boundary-id" if boundary else "base-id"
            excluded = argv[argv.index("--not") + 1:] if "--not" in argv else []
            files = "shared.py\na.py\n" if revision in excluded else "wrong-base.py\n"
            if merge_parents and "partner-commit" not in excluded:
                files += "partner.py\n"
            return finished(stdout=files)
        if "diff" in argv:
            if "HEAD" in argv:
                return finished(stdout="shared.py\n")
            revision = "boundary-id" if boundary else "base-id"
            files = "shared.py\na.py\n" if revision in argv else "wrong-base.py\n"
            return finished(stdout=files + ("partner.py\n" if merge_parents else ""))
        if "ls-files" in argv:
            return finished(stdout="z.py\nshared.py\n" if "--exclude-standard" in argv else "z.py\nshared.py\nignored.py\n")
        raise AssertionError(argv)

    def run(argv, **kwargs):
        calls.append(argv)
        if "--check" in argv:
            return finished(returncode=check_exit)
        state["after_widen"] = True
        return finished()

    monkeypatch.setattr(subprocess, "run", git_run)
    assert widen.jj_widen_request(root, environ, run=run) is None
    command = [LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)]
    assert calls == [command + ["--check"] if call == "check" else command for call in expected_calls]
    assert capsys.readouterr() == ("", "")
    if expected_calls == ["check"]:
        assert json.loads(record.read_text()) == previous[initial]
        assert record.stat().st_mtime_ns == before
    elif "widen" in expected_calls:
        assert json.loads(record.read_text()) == now


@pytest.mark.parametrize("outcome, tail", [
    pytest.param(OSError("cannot start child"), "cannot start child", id="os-error"),
    pytest.param(SimpleNamespace(returncode=7, stdout="", stderr=None),
                 "exit 7 (the widen's stderr is above)", id="exit-7"),
    pytest.param(SimpleNamespace(returncode=3, stdout="", stderr=None),
                 "exit 3 (the widen's stderr is above)", id="exit-3"),
])
def test_failure_prints_one_stderr_line_without_raising(capsys, finished, ccwuji_request, outcome, tail):
    calls = []
    root, manifest = ccwuji_request
    environ = {"CODETEAM_MANIFEST": str(manifest)}

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if "--check" in argv:
            return finished(returncode=1)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    assert widen.jj_widen_request(root, environ, run=run) is None
    assert calls == [
        ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root), "--check"],
         {"capture_output": True, "text": True, "env": environ}),
        ([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
         {"stdout": subprocess.PIPE, "text": True, "env": environ}),
    ]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"zone-tool: request folder not widened: {tail}\n"


def test_unreadable_manifest_skips_history_and_widen(monkeypatch):
    read = Mock(side_effect=JjError("unreadable manifest"))
    monkeypatch.setattr(codeteam_jj, "codeteam_jj_manifest", read)
    monkeypatch.setattr(codeteam_jj, "codeteam_jj_history", Mock(side_effect=AssertionError))
    widen.jj_widen_request(FOLDER, {"CODETEAM_MANIFEST": MANIFEST}, run=pytest.fail)
    read.assert_called_once_with(MANIFEST)
