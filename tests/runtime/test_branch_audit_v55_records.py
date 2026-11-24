import json

import pytest

from test_v55_walkers import branch_git, team


@pytest.mark.parametrize("state,branch,expected_local,expected_remote", [
    ("live", "wo/z/item", [], []),
    ("held", "wo/z/item", [], []),
    ("published", "wo/z/item", ["wo/z/item"], ["refs/backup/wo/z/orphan", "wo/z/item"]),
    ("retired", "wo/z/item", ["wo/z/item"], ["refs/backup/wo/z/orphan", "wo/z/item"]),
    ("integration", "integration", [], []),
    ("landing", "landing", [], []),
], ids=["live", "held", "published", "retired", "integration", "landing"])
def test_branch_leftovers_v55_records(runtime_codeteam, tmp_path, branch_git, state, branch,
                                      expected_local, expected_remote):
    wo_dir = tmp_path / "land" / "wo"
    wo_dir.mkdir(parents=True)
    local = ""
    backup = f"a refs/backup/{branch}\n"
    worktrees = ""
    if state in {"live", "held", "published", "retired"}:
        local = f"a {branch}\n"
        backup += "b refs/backup/wo/z/orphan\n"
        suffix = {"live": ".json", "held": ".retired.json", "published": ".landed.json",
                  "retired": ".retired.json"}[state]
        record = {"held": {"because": "review", "at": "2026-01-01T00:00:00Z"}} if state == "held" else {}
        if state == "published":
            record = {"change_id": "change-1"}
            (tmp_path / "land" / "v55-published.jsonl").write_text(json.dumps({
                "time": "2026-01-01T00:00:00Z", "commit": "abc", "change_id": "change-1",
                "zone": "z", "landed": "2026-01-01T00:00:00Z",
            }) + "\n")
        for name in ("item", "orphan"):
            (wo_dir / f"{name}{suffix}").write_text(json.dumps(record))
        if state in {"published", "retired"}:
            worktrees = f"worktree /fixture\nbranch refs/heads/{branch}\n\n"
    branch_git(local, f"a refs/heads/{branch}\n", backup, worktrees=worktrees)
    t = team({"land": {"v55": True, "landing": "landing"}}, tmp_path)
    t.root = tmp_path
    result = runtime_codeteam.branch_leftovers(t, {"lanes": {}})
    assert result[0] == expected_local
    assert result[1] == expected_remote
