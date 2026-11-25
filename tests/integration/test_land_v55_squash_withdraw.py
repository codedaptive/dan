"""Squash-withdraw's command boundary joined to real jj, Git refs and review records.

The shared throwaway-team fixture isolates both tools' configuration and checks
that the user's jj configuration is unchanged. No live team is contacted.
"""

from datetime import datetime
import fcntl
import json

from test_land_v55_real import (
    TeamSandbox, commit_request, initial_squash, pytestmark, repository_seed, sandbox,
)


def test_withdraw_joins_review_records_to_git_archive_without_jj_import(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    box.land("send-back", change, commit, "--finding", "app/a.txt:1", "2", "replace this squash")
    box.land("approve", change, commit)
    approval = box.land_dir / "approvals" / f"{commit}.json"
    sent_back = box.land_dir / "sent-back" / f"{change}.json"
    assert approval.is_file() and sent_back.is_file()

    result = box.land("squash-withdraw", "app", "--reason", "replace the reviewed approach")

    ref = f"refs/archive/squash/{change}"
    assert result.stdout == f"withdrew {change} {commit}; kept as {ref}\n"
    record = json.loads((box.land_dir / "withdrawn" / f"{change}.json").read_text())
    assert {key: value for key, value in record.items() if key != "time"} == {
        "change_id": change, "commit_id": commit, "zone": "app",
        "reason": "replace the reviewed approach", "ref": ref, "approved": commit,
    }
    assert datetime.fromisoformat(record["time"]).tzinfo is not None
    assert not approval.exists()
    assert not sent_back.exists()
    assert not (box.repo / ".jj/codeteam-squash-zone%2Fapp").exists()
    assert not (box.land_dir / "v55-landing.json").exists()
    assert box.git("rev-parse", ref).stdout.strip() == commit
    assert box.git("show", f"{ref}:app/a.txt").stdout == "reviewed feature\n"
    box.jj("git", "import")
    assert box.jj("log", "--no-graph", "-r", f"present({change})", "-T", "change_id").stdout == ""
    assert box.git("rev-parse", ref).stdout.strip() == commit
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed


def test_withdraw_joins_review_cleanup_to_land_change_and_show_refusal(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    box.land("approve", change, commit)
    assert box.land("show", change, "--since-approval").stdout == ""
    integration = box.git("rev-parse", "integration").stdout

    box.land("squash-withdraw", "app", "--reason", "start a new review")

    # The archived commit still resolves even though its old change ID no longer names a commit;
    # these refusals must come from retired squash/review state, not failed lookup.
    refused = box.land("land-change", commit, expected=5)
    assert f"no zone's squash out is at {commit}" in refused.stderr
    refused = box.land("show", commit, "--since-approval", expected=5)
    assert "no approval recorded" in refused.stderr
    assert box.git("rev-parse", "integration").stdout == integration
    assert not (box.land_dir / "v55-landing.json").exists()


def test_withdraw_joins_real_zit_lock_to_gate_exit_without_retiring_squash(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    with (box.repo / ".jj/codeteam-zit-zone%2Fapp.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        refused = box.land("squash-withdraw", "app", "--reason", "retry later", expected=3)
    assert "zone/app holds its ZIT lock" in refused.stderr
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert (box.repo / ".jj/codeteam-squash-zone%2Fapp").read_text() == f"{change}\n"
    assert not (box.land_dir / "withdrawn" / f"{change}.json").exists()
    # A refusal releases the queue lock as well as leaving the squash intact.
    box.land("squash-withdraw", "app", "--reason", "lock released")
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed


def test_withdraw_joins_land_change_pending_record_to_refusal_and_preserves_verdict(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    box.land("approve", change, commit)
    box.land("land-change", change)
    pending = box.land_dir / "v55-landing.json"
    waiting = pending.read_bytes()
    assert json.loads(waiting)["change_id"] == change
    approval = (box.land_dir / "approvals" / f"{commit}.json").read_bytes()
    integration = box.git("rev-parse", "integration").stdout

    refused = box.land("squash-withdraw", "app", "--reason", "not before verdict", expected=5)

    assert f"{change} is on integration waiting for its verdict" in refused.stderr
    assert pending.read_bytes() == waiting
    assert (box.land_dir / "approvals" / f"{commit}.json").read_bytes() == approval
    assert box.git("rev-parse", "integration").stdout == integration
    assert box.commit_id(change) == commit
    assert (box.repo / ".jj/codeteam-squash-zone%2Fapp").read_text() == f"{change}\n"
    assert not (box.land_dir / "withdrawn" / f"{change}.json").exists()
    assert box.git("for-each-ref", f"refs/archive/squash/{change}").stdout == ""


def test_withdraw_joins_open_jj_workspace_to_gate_exit_and_allows_retry(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    request = box.cut("still-open")

    refused = box.land("squash-withdraw", "app", "--reason", "join requests first", expected=3)

    assert "folders open on its work: rwt-still-open" in refused.stderr
    assert request.is_dir()
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert not (box.land_dir / "withdrawn" / f"{change}.json").exists()
    box.land("folder-remove", "still-open")
    box.land("squash-withdraw", "app", "--reason", "request retired")
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed


def test_withdraw_joins_later_work_to_kept_zone_and_recorded_retirement(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    tree = commit_request(box, "later-edit", "app/a.txt", "later edit depends on reviewed feature\n")
    box.land("join", "later-edit")
    assert not tree.exists()
    assert box.record("later-edit", "retired.json")["joined"]
    assert box.record("later-edit", "retired.json")["removed_by"] == "join"

    result = box.land("squash-withdraw", "app", "--reason", "resolve without reviewed feature")

    assert result.returncode == 0
    assert result.stdout == f"withdrew {change} {commit}; kept as refs/archive/squash/{change}\n"
    assert box.jj("log", "--no-graph", "-r", "main..zone/app", "-T", 'if(conflict, "conflicted\\n")').stdout == ""
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "later edit depends on reviewed feature\n"
    assert box.jj("file", "show", "-r", "zone/app-", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app--") == box.seed
    assert not (box.repo / ".jj/codeteam-squash-zone%2Fapp").exists()
    record = json.loads((box.land_dir / "withdrawn" / f"{change}.json").read_text())
    assert record["commit_id"] == commit
    assert record["approved"] is None
    assert box.git("rev-parse", f"refs/archive/squash/{change}").stdout.strip() == commit
    assert box.jj("log", "--no-graph", "-r", f"present({change})", "-T", "change_id").stdout == ""


def test_withdraw_joins_next_squash_command_to_fresh_change_identity(sandbox: TeamSandbox) -> None:
    box = sandbox
    withdrawn, archived = initial_squash(box)
    box.land("squash-withdraw", "app", "--reason", "replace rather than rework")
    tree = commit_request(box, "replacement", "app/b.txt", "independent replacement\n")
    box.land("join", "replacement")
    assert not tree.exists()
    assert box.record("replacement", "retired.json")["joined"]
    assert box.record("replacement", "retired.json")["removed_by"] == "join"

    result = box.land("squash", "app", "-m", "replacement approach")

    verb, change, commit = result.stdout.split()
    assert verb == "squash"
    assert change != withdrawn
    assert commit != archived
    assert box.commit_id(change) == commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.jj("file", "show", "-r", change, "app/b.txt").stdout == "independent replacement\n"
    assert (box.repo / ".jj/codeteam-squash-zone%2Fapp").read_text() == f"{change}\n"
    assert box.git("rev-parse", f"refs/archive/squash/{withdrawn}").stdout.strip() == archived
