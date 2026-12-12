import json
import sys
from datetime import datetime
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
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 0, 0, 0, [], []))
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
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda team, manifest: ([], [], [], 1, 1, 1, ["zone/x"], []))
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "backup behind, next push due: 1\n  zone/x\n" in output
    assert "allowed but GitHub differs (or lacks it)" not in output
    assert output.splitlines()[-1] == "clean: only the allowed branches; GitHub's backups catch up at the next push"


def test_branch_audit_behind_and_unmirrored_exits_one(runtime_codeteam, monkeypatch, audit_setup, capsys):
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda team, manifest: ([], [], ["zone/y"], 2, 2, 2, ["zone/x"], []))
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    assert exc.value.code == 1
    output = capsys.readouterr().out
    assert "allowed but GitHub differs (or lacks it): 1\n  zone/y\n" in output
    assert "backup behind, next push due: 1\n  zone/x\n" in output
    assert output.index("allowed but GitHub differs (or lacks it): 1") < output.index("backup behind, next push due: 1")
    assert "clean:" not in output


@pytest.mark.parametrize("failed_args", [
    ("ls-remote", "--heads", "origin"),
    ("ls-remote", "origin", "refs/backup/*"),
], ids=["heads", "backups"])
def test_branch_audit_failed_remote_read(runtime_codeteam, tmp_path, monkeypatch, capsys, failed_args):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "fixture"\nrepo = {json.dumps(str(tmp_path))}\nbase = "main"\n'
                        f'worktree_root = {json.dumps(str(tmp_path))}\n[land]\nv55 = true\n')
    (tmp_path / "team").mkdir()
    (tmp_path / "team" / "team.json").write_text(json.dumps({"lanes": {"x": {}}}))
    error = "fatal: unable to access 'https://x/': Could not resolve host: x"

    def run(argv, **kwargs):
        failed = tuple(argv[3:]) == failed_args
        return SimpleNamespace(returncode=1 if failed else 0, stdout="", stderr=error + "\n" if failed else "")

    monkeypatch.setattr(runtime_codeteam, "subprocess", SimpleNamespace(run=run))
    monkeypatch.setattr(sys, "argv", ["codeteam", "branch-audit", str(manifest)])
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert exc.value.code == 2
    assert "ls-remote" in output
    assert error in output
    assert "branches:" not in output
    assert "here, not allowed" not in output
    assert "on GitHub, not allowed" not in output
    assert "allowed but GitHub differs" not in output
    assert "backup behind" not in output
    assert "sweep due" not in output
    assert "clean:" not in output


@pytest.mark.parametrize("extra,behind,expected_status", [
    ("", False, 0),
    ("b refs/backup/stray\n", True, 1),
], ids=["sweep-due-only", "sweep-due-and-extra"])
def test_branch_audit_sweep_due(runtime_codeteam, tmp_path, branch_git, monkeypatch, capsys,
                                extra, behind, expected_status):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            fixed = cls.fromisoformat("2026-12-10T10:00:00-06:00")
            return fixed.astimezone(tz) if tz is not None else fixed

    monkeypatch.setattr(runtime_codeteam, "datetime", FixedDateTime)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "fixture"\nrepo = {json.dumps(str(tmp_path))}\nbase = "main"\n'
                        f'worktree_root = {json.dumps(str(tmp_path))}\n[land]\nv55 = true\n')
    (tmp_path / "team").mkdir()
    (tmp_path / "team" / "team.json").write_text(json.dumps({"lanes": {"x": {}}}))
    (tmp_path / "land").mkdir()
    (tmp_path / "land" / "v55-published.jsonl").write_text(json.dumps({
        "time": "2026-12-10T09:50:00-06:00", "zone": "z", "wos": ["item"],
    }) + "\n")
    local = "a zone/x\n" if behind else ""
    backup = "b refs/backup/zone/x\n" if behind else ""
    branch_git(local, "", backup + "a refs/backup/req/z/rwt-item\n" + extra,
               merge_base={("merge-base", "b", "a"): "b\n"})
    monkeypatch.setattr(sys, "argv", ["codeteam", "branch-audit", str(manifest)])
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.main()
    output = capsys.readouterr().out
    assert "sweep due: 1\n  refs/backup/req/z/rwt-item\n" in output
    assert exc.value.code == expected_status
    if behind:
        assert output.index("backup behind, next push due: 1") < output.index("sweep due: 1")
