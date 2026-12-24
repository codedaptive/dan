# codechi:test zit
"""Dispatch ccdan verbs to their promised entry points."""

import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from dan.paths.mail_outbox import mail_outbox


ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("verb", "entry"),
    [
        ("land", "dan.runtime.doors.entries.land.land"),
        ("loop", "dan.runtime.doors.entries.loop.loop"),
        ("check-team", "dan.runtime.doors.entries.check_team.check_team"),
        ("check-manifests", "dan.runtime.doors.entries.check_manifests.check_manifests"),
        ("own", "dan.runtime.doors.entries.own.own"),
        ("continue", "dan.runtime.doors.entries.continue_sessions.continue_sessions"),
        ("rt", "dan.runtime.doors.entries.rt.rt"),
        ("question", "dan.runtime.doors.entries.question.question"),
        ("type-all", "dan.runtime.doors.entries.type_all.type_all"),
        ("mail-forward", "dan.runtime.doors.entries.mail_forward.mail_forward"),
    ],
)
def test_program_dispatch(monkeypatch, verb, entry):
    main = runpy.run_path(str(ROOT / "bin/ccdan"), run_name="ccdan")["main"]
    calls = []

    def record(root, argv):
        calls.append((root, argv))
        return 37

    monkeypatch.setattr(entry, record)
    assert main([verb, "a", "--flag", "b"]) == 37
    assert calls == [(ROOT, ["a", "--flag", "b"])]


@pytest.mark.parametrize("verb", ["init", "plan-check"])
def test_codeteam_dispatch(monkeypatch, verb):
    main = runpy.run_path(str(ROOT / "bin/ccdan"), run_name="ccdan")["main"]
    calls = []

    def record(root, argv):
        calls.append((root, argv))
        return 37

    monkeypatch.setattr("dan.runtime.doors.entries.codeteam.codeteam", record)
    assert main([verb, "a", "--flag", "b"]) == 37
    assert calls == [(ROOT, [verb, "a", "--flag", "b"])]


@pytest.mark.parametrize("verb", ["promote", "publish", "install"])
def test_missing_verb_refusal(capsys, verb):
    main = runpy.run_path(str(ROOT / "bin/ccdan"), run_name="ccdan")["main"]
    try:
        result = main([verb, "a", "--flag", "b"])
    except SystemExit as exc:
        result = exc.code
    assert result == 2
    assert capsys.readouterr().err.splitlines()[0].startswith(f"ccdan {verb}: ")


def test_up_dispatch(monkeypatch):
    main = runpy.run_path(str(ROOT / "bin/ccdan"), run_name="ccdan")["main"]
    calls = []

    def record(argv):
        calls.append(argv)

    monkeypatch.setattr("codeteam2.cli.main", record)
    main(["up", "a", "--flag", "b"])
    assert calls == [["up", "a", "--flag", "b"]]


@pytest.mark.parametrize(
    ("verb", "filename"),
    [
        ("buildq", "codeteam-buildq"),
        ("slot", "codeteam-slot"),
        ("watchdog", "codeteam-watchdog"),
        ("throttle", "codeteam-throttle"),
        ("start", "codeteam-start"),
        ("stop", "codeteam-stop"),
        ("move", "codeteam-move"),
        ("statusline", "codeteam-statusline"),
    ],
)
def test_bin_dispatch(monkeypatch, verb, filename):
    main = runpy.run_path(str(ROOT / "bin/ccdan"), run_name="ccdan")["main"]
    calls = []

    class ExecCalled(Exception):
        pass

    def record(path, argv):
        calls.append((path, argv))
        raise ExecCalled

    monkeypatch.setattr(os, "execv", record)
    with pytest.raises(ExecCalled):
        main([verb, "a", "--flag", "b"])
    path = ROOT / "bin" / filename
    assert path.is_file()
    assert calls == [(path, [str(path), "a", "--flag", "b"])]


@pytest.mark.parametrize("argv", [["nope"], []], ids=["unknown", "empty"])
def test_refused_dispatch(capsys, argv):
    from dan.runtime.doors.codeteam_verbs import codeteam_verbs

    namespace = runpy.run_path(str(ROOT / "bin/ccdan"), run_name="ccdan")
    try:
        result = namespace["main"](argv)
    except SystemExit as exc:
        result = exc.code
    assert result == 2
    stderr = capsys.readouterr().err
    listing = next(line for line in stderr.splitlines() if line.startswith("Subcommands:"))
    programs = set(namespace["PROGRAMS"])
    bins = set(namespace["BINS"])
    verbs = set(codeteam_verbs())
    assert programs and bins and verbs
    assert set(listing.removeprefix("Subcommands:").split()) >= programs | bins | verbs


def test_split_install_dispatch(tmp_path):
    checkout = tmp_path / "checkout"
    (checkout / "bin").mkdir(parents=True)
    shutil.copyfile(ROOT / "bin/ccdan", checkout / "bin/ccdan")
    (checkout / "lib").symlink_to(ROOT / "lib")
    home = tmp_path / "home"
    mail_outbox(home).mkdir(parents=True)
    result = subprocess.run(
        [sys.executable, str(checkout / "bin/ccdan"), "mail-forward"],
        env={"HOME": str(home), "TMPDIR": str(tmp_path), "PATH": os.environ["PATH"]},
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    state = home / ".local/state/codeteam-mail-forward"
    assert (state / "failed").is_dir()
    assert (state / "lock").exists()
