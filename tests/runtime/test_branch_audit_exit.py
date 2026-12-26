# codechi:test zut
"""Audit output and status depend on the inventory, independent of command parsing."""
from types import SimpleNamespace

import pytest
from dan.runtime.api_resume import branches


@pytest.fixture
def audit(runtime_session, tmp_path, monkeypatch):
    team = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json")
    runtime_session.ports.files.write_text(team.team_file, '{"lanes": {}}')

    def run(*, missing=(), extra=(), note="", error=None):
        def inventory(session, t, record):
            if error:
                raise RuntimeError(error)
            return [], extra, missing, 2, 2, 2, note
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
    assert audit(missing=["zone/y"]) == 1
    output = capsys.readouterr().out
    assert "allowed but GitHub differs (or lacks it): 1\n  zone/y\n" in output
    assert "clean:" not in output


@pytest.mark.parametrize("extra", [[], ["stray"]])
def test_zone_note_follows_the_counts_and_keeps_the_exit_code(audit, capsys, extra):
    assert audit(note="zone copies not checked", extra=extra) == int(bool(extra))
    assert capsys.readouterr().out.splitlines()[1] == "zone copies not checked"


def test_remote_failure_never_reports_clean(audit, capsys):
    assert audit(error="git ls-remote: fatal: offline") == 2
    result = capsys.readouterr()
    assert not result.out
    assert result.err == "branch-audit: git ls-remote: fatal: offline\n"
