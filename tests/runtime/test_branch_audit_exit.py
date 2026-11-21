import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def audit_setup(runtime_codeteam, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["codeteam", "branch-audit", "/fixture/x.toml"])
    monkeypatch.setattr(runtime_codeteam, "Team", lambda manifest: SimpleNamespace(home=Path("/fixture")))
    monkeypatch.setattr(runtime_codeteam, "load_team", lambda team: {})
    monkeypatch.setattr(Path, "exists", lambda self: False)


def test_branch_audit_clean_exits_zero(runtime_codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 0, 0, 0, []))
    try:
        runtime_codeteam.main()
    except SystemExit as exc:
        status = 0 if exc.code is None else exc.code
    else:
        status = 0
    assert status == 0
    assert capsys.readouterr().out == (
        "branches: 0 here, 0 on GitHub; allowed by the rule: 0 here\n"
        "clean: only the allowed branches, and GitHub matches\n"
    )


def test_branch_audit_behind_only_exits_zero(runtime_codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 1, 1, 1, ["zone/x"]))
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "backup behind, next push due: 1\n  zone/x\n" in output
    assert "allowed but GitHub differs (or lacks it)" not in output
    assert output.splitlines()[-1] == "clean: only the allowed branches; GitHub's backups catch up at the next push"


def test_branch_audit_behind_and_unmirrored_exits_one(runtime_codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda team, manifest: ([], [], ["zone/y"], 2, 2, 2, ["zone/x"]))
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    assert exc.value.code == 1
    output = capsys.readouterr().out
    assert "allowed but GitHub differs (or lacks it): 1\n  zone/y\n" in output
    assert "backup behind, next push due: 1\n  zone/x\n" in output
    assert output.index("allowed but GitHub differs (or lacks it): 1") < output.index("backup behind, next push due: 1")
    assert "clean:" not in output


@pytest.mark.parametrize(
    "extra_local,extra_remote,unmirrored",
    [
        (["stray-local"], [], []),
        ([], ["stray-remote"], []),
        ([], [], ["allowed-unmirrored"]),
    ],
    ids=["local-not-allowed", "github-not-allowed", "allowed-unmirrored"],
)
def test_branch_audit_leftovers_exit_one(
    runtime_codeteam, monkeypatch, audit_setup, extra_local, extra_remote, unmirrored
):
    monkeypatch.setattr(
        runtime_codeteam, "branch_leftovers",
        lambda team, manifest: (extra_local, extra_remote, unmirrored, 1, 1, 1, []),
    )
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    assert exc.value.code == 1
