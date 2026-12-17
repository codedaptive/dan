# codechi:test zut
import sys
from types import SimpleNamespace
"""Atomic cleanup preserves a branch that moved after the landing guard."""
import io
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.lane_cleanup_landing import lane_cleanup_landing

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
                                    session_of=lambda team, zone: f"Coord-{zone}", now=lambda: "NOW", ports=SimpleNamespace(error=lambda msg: print(msg, file=sys.stderr)))

    return team, rec, calls, logs, run


@pytest.mark.parametrize("update_code, head, remove_code, case", [
    (0, TIP, 0, "at-tip"), (1, HEAD, 0, "moved"), (1, None, 0, "missing"),
    (1, TIP, 0, "unchanged"), (0, TIP, 1, "remove-failed"),
], ids=["at-tip", "moved", "missing", "unchanged", "remove-failed"])
def test_lane_cleanup_landing(update_code, head, remove_code, case):
    team, rec, calls, logs, run = setup(update_code=update_code, head=head, remove_code=remove_code)
    stderr = io.StringIO()
    with redirect_stderr(stderr):
        assert run() == (HEAD if case == "moved" else None)
    update = (Path("/repo"), ("update-ref", "-d", "refs/heads/wo/A/agent-moved1", TIP), False)
    remove = (Path("/repo"), ("worktree", "remove", "--force", "/tree/w"), False)
    if case == "remove-failed":
        assert len(calls) == 2 and calls[1][1] == ("worktree", "remove", "--force", "/tree/w")
    else:
        assert calls == ([update] if case == "moved" else [update, remove])
    if case == "moved":
        assert rec["kept_branch"] == {"tip": "1111111111222222222233333333334444444444", "head": "aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd"}
        team.notify.assert_called_once()
        to, kind, text = team.notify.call_args.args
        assert (to, kind) == ("Coord-A", "NOTE")
        assert text.startswith("agent-moved1: landed at")
        assert all(s in text for s in ("wo/A/agent-moved1", "1111111111", "aaaaaaaaaa"))
        assert "land" in text.lower() and "new work order" in text.lower()
        assert len(logs) == 1 and logs[0]["wos"] == ["agent-moved1"]
        assert logs[0]["kept_branch"] == {"tip": TIP, "head": HEAD}
        assert len(stderr.getvalue().splitlines()) == 1
    else:
        team.notify.assert_not_called()
        if case == "at-tip":
            assert logs == []
        elif case == "unchanged":
            assert logs == [{"time": "NOW", "wos": ["agent-moved1"], "cleanup_error": f"update-ref -d refs/heads/wo/A/agent-moved1 {TIP}", "detail": "git failure"}]
        else:
            assert len(logs) == 1 and logs[0]["wos"] == ["agent-moved1"]
            assert "cleanup_error" in logs[0] and "git failure" in logs[0]["detail"]
