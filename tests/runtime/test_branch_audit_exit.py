# codechi:test zut
"""Audit output and status depend on the inventory, independent of command parsing."""
from types import SimpleNamespace

import pytest
from branch_cases import branch_team
from dan.runtime.api_resume import branches
from dan.runtime.heads_name import heads_name
from dan.model.process import Result


@pytest.fixture
def audit(runtime_session, tmp_path, monkeypatch):
    team = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json", heads_remote=None)
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {}}')

    def run(*, behind=(), due=(), missing=(), extra=(), error=None, heads_remote=None):
        team.heads_remote = heads_remote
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
        "branches: 2 here, 2 on origin; allowed by the rule: 2 here\n"
        "clean: only the allowed branches, and origin matches\n"
    )


def test_branch_audit_behind_and_unmirrored_exits_one(audit, capsys):
    assert audit(behind=["zone/x"], missing=["zone/y"]) == 1
    output = capsys.readouterr().out
    assert output.index("allowed but origin differs (or lacks it): 1\n  zone/y") < output.index("backup behind")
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
        "branches: 3 here; allowed by the rule: 3 here\n"
        "clean: only the allowed branches\n"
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


@pytest.mark.parametrize("heads_remote,expected", [
    pytest.param(None,
                 "branches: 2 here, 2 on origin; allowed by the rule: 2 here\n"
                 "on origin, not allowed: 1\n  stray\n", id="origin"),
    pytest.param("https://user:s3cr3t@github.com/o/r.git",
                 "branches: 2 here, 2 on https://github.com/o/r.git; allowed by the rule: 2 here\n"
                 "on https://github.com/o/r.git, not allowed: 1\n  stray\n", id="credentials"),
    pytest.param("/srv/heads.git",
                 "branches: 2 here; allowed by the rule: 2 here\n"
                 "on the remote, not allowed: 1\n  stray\n", id="local"),
])
def test_branch_audit_remote_labels(audit, capsys, heads_remote, expected):
    assert audit(extra=["stray"], heads_remote=heads_remote) == 1
    assert capsys.readouterr().out == expected


@pytest.mark.parametrize("remote,stderr,expected", [
    pytest.param("https://user:s3cr3t@github.com/o/r.git",
                 b"fatal: unable to access 'https://user:s3cr3t@github.com/o/r.git/'",
                 "branch-audit: git ls-remote --heads https://github.com/o/r.git: fatal: unable to access 'https://github.com/o/r.git/'\n",
                 id="credentials"),
    pytest.param("https://host/o/r.git",
                 b"fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied",
                 "branch-audit: git ls-remote --heads https://host/o/r.git: fatal: unable to access 'https://host/o/r.git/': denied\n",
                 id="clean-remote-credentials"),
])
def test_branch_audit_remote_error_scrubs_credentials(runtime_session, tmp_path, capsys, remote, stderr, expected):
    team = branch_team({}, tmp_path / "repo")
    team.heads_remote = remote
    team.team_file = tmp_path / "team.json"
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {}}')

    def git(request):
        args = tuple(request.argv[3:])
        if args == ("ls-remote", "--heads", remote):
            return 0, Result(1, stderr=stderr)
        return 0, Result(0, stdout=b"")

    runtime_session.ports.proc.programs["git"] = git
    assert branches.cmd_branch_audit(runtime_session, team, None) == 2
    err = capsys.readouterr().err
    assert "s3cr3t" not in err
    assert err == expected


def test_remote_failure_never_reports_clean(audit, capsys):
    assert audit(error="git ls-remote: fatal: offline") == 2
    result = capsys.readouterr()
    assert not result.out
    assert result.err == "branch-audit: git ls-remote: fatal: offline\n"


@pytest.mark.parametrize("remote,expected", [
    pytest.param(None, "origin", id="none-default"),
    pytest.param("", "origin", id="empty"),
    pytest.param("origin", "origin", id="origin"),
    pytest.param("https://host/o/r.git", "https://host/o/r.git", id="url"),
    pytest.param("https://user:tok@host/o/r.git", "https://host/o/r.git", id="credentials"),
    pytest.param("none", None, id="disabled"),
    pytest.param(" none ", None, id="disabled-padded"),
    pytest.param("/srv/heads.git", None, id="absolute-path"),
    pytest.param("./x", None, id="relative-path"),
    pytest.param("../x", None, id="parent-path"),
])
def test_heads_name(remote, expected):
    assert heads_name(remote) == expected
