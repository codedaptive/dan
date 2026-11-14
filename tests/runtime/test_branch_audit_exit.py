import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in (
            "CT_COMPACT_HOURS",
            "CT_EXIT_HOURS",
            "CT_SWAP_IDLE_MIN",
            "CT_API_RESUME_PER_RUN",
        ):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def audit_setup(codeteam, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["codeteam", "branch-audit", "/fixture/x.toml"])
    monkeypatch.setattr(codeteam, "Team", lambda manifest: SimpleNamespace(home=Path("/fixture")))
    monkeypatch.setattr(codeteam, "load_team", lambda team: {})
    monkeypatch.setattr(Path, "exists", lambda self: False)


def test_branch_audit_clean_exits_zero(codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 0, 0, 0, []))
    try:
        codeteam.main()
    except SystemExit as exc:
        status = 0 if exc.code is None else exc.code
    else:
        status = 0
    assert status == 0
    assert capsys.readouterr().out == (
        "branches: 0 here, 0 on GitHub; allowed by the rule: 0 here\n"
        "clean: only the allowed branches, and GitHub matches\n"
    )


def test_branch_audit_behind_only_exits_zero(codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 1, 1, 1, ["zone/x"]))
    with pytest.raises(SystemExit) as exc:
        codeteam.main()
    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "backup behind, next push due: 1\n  zone/x\n" in output
    assert "allowed but GitHub differs (or lacks it)" not in output
    assert output.splitlines()[-1] == "clean: only the allowed branches; GitHub's backups catch up at the next push"


def test_branch_audit_behind_and_unmirrored_exits_one(codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda team, manifest: ([], [], ["zone/y"], 2, 2, 2, ["zone/x"]))
    with pytest.raises(SystemExit) as exc:
        codeteam.main()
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
    codeteam, monkeypatch, audit_setup, extra_local, extra_remote, unmirrored
):
    monkeypatch.setattr(
        codeteam, "branch_leftovers",
        lambda team, manifest: (extra_local, extra_remote, unmirrored, 1, 1, 1, []),
    )
    with pytest.raises(SystemExit) as exc:
        codeteam.main()
    assert exc.value.code == 1
