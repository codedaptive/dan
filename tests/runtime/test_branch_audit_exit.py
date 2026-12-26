# codechi:test zut
"""Audit output and status depend on the inventory, independent of command parsing."""
from types import SimpleNamespace

import pytest
from branch_cases import branch_team
from dan.runtime.api_resume import branches


@pytest.fixture
def audit(runtime_session, tmp_path, monkeypatch):
    team = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json")
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {}}')

    def run(*, behind=(), due=(), missing=(), extra=(), error=None):
        def inventory(session, t, record):
            if error:
                raise RuntimeError(error)
            return [], extra, missing, 2, 2, 2, behind, due
        monkeypatch.setattr(branches, "branch_leftovers", inventory)
        return branches.cmd_branch_audit(runtime_session, team, None)

    return run


def test_branch_audit_clean_exits_zero(audit, capsys):
    assert audit() == 0
    assert capsys.readouterr().out == (
        "branches: 2 here, 2 on GitHub; allowed by the rule: 2 here\n"
        "clean: only the allowed branches, and GitHub matches\n"
    )


def test_branch_audit_behind_and_unmirrored_exits_one(audit, capsys):
    assert audit(behind=["zone/x"], missing=["zone/y"]) == 1
    output = capsys.readouterr().out
    assert output.index("allowed but GitHub differs (or lacks it): 1\n  zone/y") < output.index("backup behind")
    assert "clean:" not in output


@pytest.mark.parametrize("extra", [[], ["stray"]])
def test_due_and_behind_are_informational(audit, capsys, extra):
    assert audit(behind=["zone/x"], due=["req/z/rwt-item"], extra=extra) == int(bool(extra))
    out = capsys.readouterr().out
    assert out.index("backup behind, next push due: 1") < out.index("sweep due: 1")
    assert ("clean:" in out) == (not extra)


@pytest.mark.parametrize("local", [
    pytest.param("a develop\nb release\nc pin/tool\n", id="heads-off"),
])
def test_branch_audit_heads_off(runtime_session, branch_git, tmp_path, capsys, local):
    team = branch_team({"land": {"enabled": True, "v55": True}, "branch_keep": ["release"]}, tmp_path / "repo")
    team.base = "develop"
    team.heads_remote = "none"
    team.home = tmp_path
    team.team_file = tmp_path / "team.json"
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {}}')
    calls = branch_git(local, "")
    assert branches.cmd_branch_audit(runtime_session, team, None) == 0
    assert capsys.readouterr().out == (
        "branches: 3 here, 0 on GitHub; allowed by the rule: 3 here\n"
        "clean: only the allowed branches, and GitHub matches\n"
    )
    assert not any(call[3:5] == ["ls-remote", "--heads"] for call in calls)


def test_branch_audit_blank_candidate_exits_two(runtime_session, branch_git, tmp_path, capsys):
    team = branch_team({"land": {"v55": True}, "branches": {"candidate": ""}}, tmp_path / "repo")
    team.home = tmp_path
    team.team_file = tmp_path / "team.json"
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {}}')
    branch_git("", "")

    assert branches.cmd_branch_audit(runtime_session, team, None) == 2
    result = capsys.readouterr()
    assert result.out == ""
    assert result.err == "branch-audit: branches.candidate must be a non-empty string\n"


def test_remote_failure_never_reports_clean(audit, capsys):
    assert audit(error="git ls-remote: fatal: offline") == 2
    result = capsys.readouterr()
    assert not result.out
    assert result.err == "branch-audit: git ls-remote: fatal: offline\n"
