"""Atomic cleanup preserves a branch that moved after the landing guard."""
import io
import sys
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_cleanup_landing import lane_cleanup_landing

TIP = "1111111111222222222233333333334444444444"
HEAD = "aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd"


def setup(update_code=0, head=TIP, remove_code=0):
    calls, logs = [], []
    team = SimpleNamespace(repo=Path("/repo"), notify=Mock(), log=logs.append)
    rec = {"wo": "agent-moved1", "zone": "A", "branch": "wo/A/agent-moved1", "tree": "/tree/w"}

    def git(repo, *args, check=False):
        calls.append((repo, args, check))
        code = update_code if args[0] == "update-ref" else remove_code
        return SimpleNamespace(returncode=code, stdout="", stderr="git failure" if code else "")

    def run():
        return lane_cleanup_landing(team, rec, TIP, git=git, branch_head=lambda repo, branch: head,
                                    session_of=lambda team, zone: f"Coord-{zone}", now=lambda: "NOW")

    return team, rec, calls, logs, run


def test_at_tip_compare_deletes_ref_then_removes_tree():
    team, rec, calls, logs, run = setup()
    assert run() is None
    assert calls == [(Path("/repo"), ("update-ref", "-d", "refs/heads/wo/A/agent-moved1", TIP), False),
                     (Path("/repo"), ("worktree", "remove", "--force", "/tree/w"), False)]
    assert logs == []
    team.notify.assert_not_called()


def test_moved_branch_and_tree_are_kept_and_coordinator_told():
    team, rec, calls, logs, run = setup(update_code=1, head=HEAD)
    stderr = io.StringIO()
    with redirect_stderr(stderr):
        assert run() == HEAD
    assert calls == [(Path("/repo"), ("update-ref", "-d", "refs/heads/wo/A/agent-moved1", TIP), False)]
    assert rec["kept_branch"] == {"tip": "1111111111222222222233333333334444444444",
                                  "head": "aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd"}
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == ("Coord-A", "NOTE")
    assert text.startswith("agent-moved1: landed at")
    assert all(s in text for s in ("wo/A/agent-moved1", "1111111111", "aaaaaaaaaa"))
    assert "land" in text.lower() and "new work order" in text.lower()
    assert len(logs) == 1 and logs[0]["wos"] == ["agent-moved1"]
    assert logs[0]["kept_branch"] == {"tip": TIP, "head": HEAD}
    assert len(stderr.getvalue().splitlines()) == 1


def test_missing_branch_removes_tree_and_logs_failed_compare():
    team, rec, calls, logs, run = setup(update_code=1, head=None)
    assert run() is None
    assert calls == [(Path("/repo"), ("update-ref", "-d", "refs/heads/wo/A/agent-moved1", TIP), False),
                     (Path("/repo"), ("worktree", "remove", "--force", "/tree/w"), False)]
    assert len(logs) == 1 and logs[0]["wos"] == ["agent-moved1"]
    assert "cleanup_error" in logs[0] and "git failure" in logs[0]["detail"]
    team.notify.assert_not_called()


def test_failed_compare_with_unchanged_head_removes_tree_and_logs():
    team, rec, calls, logs, run = setup(update_code=1)
    assert run() is None
    assert calls == [(Path("/repo"), ("update-ref", "-d", "refs/heads/wo/A/agent-moved1", TIP), False),
                     (Path("/repo"), ("worktree", "remove", "--force", "/tree/w"), False)]
    assert logs == [{"time": "NOW", "wos": ["agent-moved1"],
                     "cleanup_error": f"update-ref -d refs/heads/wo/A/agent-moved1 {TIP}",
                     "detail": "git failure"}]
    team.notify.assert_not_called()


def test_worktree_removal_failure_is_logged():
    team, rec, calls, logs, run = setup(remove_code=1)
    assert run() is None
    assert len(calls) == 2 and calls[1][1] == ("worktree", "remove", "--force", "/tree/w")
    assert len(logs) == 1 and logs[0]["wos"] == ["agent-moved1"]
    assert "cleanup_error" in logs[0] and "git failure" in logs[0]["detail"]
    team.notify.assert_not_called()
