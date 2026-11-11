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
def audit_setup(codeteam, monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["codeteam", "branch-audit", str(tmp_path / "x.toml")])
    monkeypatch.setattr(codeteam, "Team", lambda manifest: SimpleNamespace(home=tmp_path))
    monkeypatch.setattr(codeteam, "load_team", lambda team: {})


def test_branch_audit_clean_exits_zero(codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 0, 0, 0))
    try:
        codeteam.main()
    except SystemExit as exc:
        status = 0 if exc.code is None else exc.code
    else:
        status = 0
    assert status == 0
    assert "clean: only the allowed branches, and GitHub matches" in capsys.readouterr().out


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
        lambda team, manifest: (extra_local, extra_remote, unmirrored, 1, 1, 1),
    )
    with pytest.raises(SystemExit) as exc:
        codeteam.main()
    assert exc.value.code == 1
