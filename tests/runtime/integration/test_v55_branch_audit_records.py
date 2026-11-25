"""ZIT: branch audit reads real land/wo records written by the test."""

import json

import pytest

from conftest import branch_team as team


@pytest.mark.parametrize("state,branch,lab,expected_local,expected_remote", [
    ("live", "wo/z/item", False, [], []),
    ("held", "wo/z/item", False, [], []),
    ("held-landed-and-retired", "wo/z/item", False, [], []),
    ("landed", "wo/z/item", False, [], []),
    ("live-and-retired", "wo/z/item", False, [], []),
    ("no-record", "wo/z/item", False, [], []),
    ("retired", "wo/z/item", False, ["wo/z/item"], ["refs/backup/wo/z/orphan", "wo/z/item"]),
    ("integration", "integration", False, [], []),
    ("landing", "landing", False, [], []),
    ("lab-integration", "integration", True, ["integration"], ["integration"]),
    ("lab-landing", "landing", True, ["landing"], ["landing"]),
    ("malformed-retired", "wo/z/item", False, [], []),
    ("malformed-landed", "wo/z/item", False, [], []),
    ("not-a-dict-retired", "wo/z/item", False, [], []),
    ("malformed-landed-and-retired", "wo/z/item", False, [], []),
    ("not-a-dict-landed-and-retired", "wo/z/item", False, [], []),
], ids=["live", "held", "held-landed-and-retired", "landed", "live-and-retired", "no-record", "retired",
        "integration", "landing", "lab-integration", "lab-landing", "malformed-retired", "malformed-landed",
        "not-a-dict-retired", "malformed-landed-and-retired", "not-a-dict-landed-and-retired"])
def test_v55_branch_audit_records(runtime_codeteam, tmp_path, branch_git, state, branch, lab,
                                  expected_local, expected_remote):
    wo_dir = tmp_path / "land" / "wo"
    wo_dir.mkdir(parents=True)
    local = f"a {branch}\n"
    backup = f"a refs/backup/{branch}\n"
    worktrees = ""
    if state not in {"integration", "landing", "lab-integration", "lab-landing"}:
        backup += "b refs/backup/wo/z/orphan\n"
        for name in ("item", "orphan"):
            record = {"wo": name, "zone": "z", "tree": f"/fixture/{name}",
                      "branch": f"wo/z/{name}", "tip": "a"}
            if state in {"live", "live-and-retired"}:
                (wo_dir / f"{name}.json").write_text(json.dumps(record))
            if state in {"landed", "held-landed-and-retired"}:
                landed = {**record, "landed_commit": "c", "landed_at": "2026-01-01T00:00:00-06:00"}
                if state == "held-landed-and-retired":
                    landed["held"] = {"because": "review", "at": "2026-01-01T00:00:00-06:00"}
                (wo_dir / f"{name}.landed.json").write_text(json.dumps(landed))
            if state in {"held", "retired", "live-and-retired", "held-landed-and-retired",
                         "malformed-landed-and-retired", "not-a-dict-landed-and-retired"}:
                retired = {**record, "retired": "2026-01-01T00:00:00-06:00"}
                if state == "held":
                    retired["held"] = {"because": "review", "at": "2026-01-01T00:00:00-06:00"}
                (wo_dir / f"{name}.retired.json").write_text(json.dumps(retired))
            if state == "malformed-retired":
                (wo_dir / f"{name}.retired.json").write_text("{not json")
            if state in {"malformed-landed", "malformed-landed-and-retired"}:
                (wo_dir / f"{name}.landed.json").write_text("{not json")
            if state == "not-a-dict-retired":
                (wo_dir / f"{name}.retired.json").write_text("[]")
            if state == "not-a-dict-landed-and-retired":
                (wo_dir / f"{name}.landed.json").write_text("[]")
        if state == "retired":
            worktrees = f"worktree /fixture\nbranch refs/heads/{branch}\n\n"
    branch_git(local, f"a refs/heads/{branch}\n", backup, worktrees=worktrees)
    t = team({"land": {"v55": True, "landing": "landing"}}, tmp_path)
    t.lab = lab
    t.root = tmp_path
    result = runtime_codeteam.branch_leftovers(t, {"lanes": {}})
    assert result[0] == expected_local
    assert result[1] == expected_remote
