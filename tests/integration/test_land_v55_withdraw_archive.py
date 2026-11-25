"""Withdrawal's command boundary joined to real Git ref locks, jj and review files.

The shared team sandbox isolates Git/jj configuration and checks user jj config
unchanged. The ordering observer delegates every jj call to the real executable.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from test_land_v55_real import (
    TeamSandbox, cl, initial_squash, pytestmark, repository_seed, sandbox,
)


@pytest.fixture
def locked_archive(sandbox: TeamSandbox) -> tuple[TeamSandbox, str, str, Path]:
    box = sandbox
    change, commit = initial_squash(box)
    box.land("approve", change, commit)
    ref = f"refs/archive/squash/{change}"
    lock = box.repo / box.git("rev-parse", "--git-path", f"{ref}.lock").stdout.strip()
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("held by the integration test\n")
    return box, change, commit, lock


def test_withdraw_git_ref_failure_keeps_real_jj_squash_and_approval(locked_archive) -> None:
    box, change, commit, lock = locked_archive
    approval = box.land_dir / "approvals" / f"{commit}.json"
    approved = approval.read_bytes()
    marker = box.repo / ".jj/codeteam-squash-zone%2Fapp"
    recorded = marker.read_bytes()
    integration = box.git("rev-parse", "integration").stdout
    ref = f"refs/archive/squash/{change}"

    refused = box.land("squash-withdraw", "app", "--reason", "retry archive later", expected=1)

    assert refused.stdout == ""
    assert f"squash-withdraw app: could not keep {commit} as {ref}:" in refused.stderr
    assert "cannot lock ref" in refused.stderr
    assert f"nothing is withdrawn: {change} is still out and its review stands; withdraw again" in refused.stderr
    assert lock.read_text() == "held by the integration test\n"
    assert approval.read_bytes() == approved
    assert marker.read_bytes() == recorded
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert box.git("rev-parse", "integration").stdout == integration
    assert box.git("for-each-ref", ref).stdout == ""
    assert not (box.land_dir / "withdrawn" / f"{change}.json").exists()
    assert not (box.land_dir / "v55-landing.json").exists()


def test_withdraw_retries_real_git_archive_after_ref_lock_is_removed(locked_archive) -> None:
    box, change, commit, lock = locked_archive
    refused = box.land("squash-withdraw", "app", "--reason", "retry archive later", expected=1)
    assert "nothing is withdrawn" in refused.stderr
    assert not (box.land_dir / "withdrawn" / f"{change}.json").exists()
    lock.unlink()

    result = box.land("squash-withdraw", "app", "--reason", "archive lock cleared")

    ref = f"refs/archive/squash/{change}"
    assert result.stdout == f"withdrew {change} {commit}; kept as {ref}\n"
    assert result.stderr == ""
    assert box.git("rev-parse", ref).stdout.strip() == commit
    assert box.git("show", f"{ref}:app/a.txt").stdout == "reviewed feature\n"
    record = json.loads((box.land_dir / "withdrawn" / f"{change}.json").read_text())
    assert record["change_id"] == change
    assert record["commit_id"] == commit
    assert record["ref"] == ref
    assert record["approved"] == commit
    assert record["reason"] == "archive lock cleared"
    assert not (box.land_dir / "approvals" / f"{commit}.json").exists()
    assert not (box.repo / ".jj/codeteam-squash-zone%2Fapp").exists()
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed
    assert box.jj("log", "--no-graph", "-r", f"present({change})", "-T", "change_id").stdout == ""


def test_withdraw_real_git_ref_holds_final_squash_commit_before_real_jj_metaedit(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, first_commit = initial_squash(box)
    box.jj("describe", "-r", change, "-m", "final reviewed squash message")
    final_commit = box.commit_id(change)
    assert final_commit != first_commit
    assert box.commit_id("zone/app") == final_commit
    ref = f"refs/archive/squash/{change}"
    assert box.git("for-each-ref", ref).stdout == ""
    real_jj = cl.codeteam_jj._jj
    observed = []

    def observe_metaedit(args, cwd, config, run):
        if args[0] == "metaedit":
            # The archive must hold the original commit before its change ID is rewritten.
            assert args == ["metaedit", "--update-change-id", change]
            assert box.git("rev-parse", ref).stdout.strip() == final_commit
            assert box.commit_id(change) == final_commit
            observed.append(final_commit)
        return real_jj(args, cwd, config, run)

    with patch.object(cl.codeteam_jj, "_jj", new=observe_metaedit):
        result = box.land("squash-withdraw", "app", "--reason", "archive the final review")

    assert observed == [final_commit]
    assert result.stdout == f"withdrew {change} {final_commit}; kept as {ref}\n"
    assert box.git("rev-parse", ref).stdout.strip() == final_commit
    assert box.git("show", "-s", "--format=%s", ref).stdout == "final reviewed squash message\n"
    assert box.jj("log", "--no-graph", "-r", f"present({change})", "-T", "change_id").stdout == ""
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed
    record = json.loads((box.land_dir / "withdrawn" / f"{change}.json").read_text())
    assert record["change_id"] == change
    assert record["commit_id"] == final_commit
    assert record["ref"] == ref
