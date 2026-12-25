# codechi:test zit
"""Classify work orders from the fake ledger and published log."""

import json

import pytest

from branch_cases import branch_team as team


@pytest.mark.parametrize("state,branch,lab,expected_local,expected_remote", [
    ("live", "wo/z/item", False, [], []),
    ("held", "wo/z/item", False, [], []),
    ("held-landed-and-retired", "wo/z/item", False, [], []),
    ("landed", "wo/z/item", False, [], []),
    ("live-and-retired", "wo/z/item", False, [], []),
    ("no-record", "wo/z/item", False, [], []),
    ("retired", "wo/z/item", False, ["wo/z/item"], ["refs/backup/wo/z/orphan", "wo/z/item"]),
    ("integration", "integration", False, [], []),
    ("landing", "landing", False, ["landing"], ["landing"]),
    ("lab-integration", "integration", True, ["integration"], ["integration"]),
    ("lab-landing", "landing", True, ["landing"], ["landing"]),
    ("malformed-retired", "wo/z/item", False, [], []),
    ("malformed-landed", "wo/z/item", False, [], []),
    ("not-a-dict-retired", "wo/z/item", False, [], []),
    ("malformed-landed-and-retired", "wo/z/item", False, [], []),
    ("not-a-dict-landed-and-retired", "wo/z/item", False, [], []),
    ("published-wos", "wo/z/item", False, ["wo/z/item"], ["wo/z/item"]),
    ("published-no-wos-key", "wo/z/item", False, [], []),
    ("published-empty-wos", "wo/z/item", False, [], []),
    ("published-and-live", "wo/z/item", False, [], []),
    ("published-and-held", "wo/z/item", False, [], []),
    ("published-other", "wo/z/item", False, [], []),
    ("published-malformed-line", "wo/z/item", False, [], []),
    ("published-longer-name", "wo/z/item", False, [], []),
    ("published-malformed-then-wos", "wo/z/item", False, ["wo/z/item"], ["wo/z/item"]),
], ids=["live", "held", "held-landed-and-retired", "landed", "live-and-retired", "no-record", "retired",
        "integration", "landing", "lab-integration", "lab-landing", "malformed-retired", "malformed-landed",
        "not-a-dict-retired", "malformed-landed-and-retired", "not-a-dict-landed-and-retired",
        "published-wos", "published-no-wos-key", "published-empty-wos", "published-and-live",
        "published-and-held", "published-other", "published-malformed-line", "published-longer-name",
        "published-malformed-then-wos"])
def test_v55_branch_audit_records(runtime_session, tmp_path, branch_git, state, branch, lab,
                                  expected_local, expected_remote):
    wo_dir = tmp_path / "land" / "wo"
    runtime_session.ports.files.ensure_folder(wo_dir)
    published_row = {"time": "2026-01-01", "commit": "c", "change_id": "x", "zone": "z", "landed": "p"}
    published = {
        "published-wos": json.dumps({**published_row, "wos": ["item"]}),
        "published-no-wos-key": json.dumps(published_row),
        "published-empty-wos": json.dumps({**published_row, "wos": []}),
        "published-and-live": json.dumps({**published_row, "wos": ["item"]}),
        "published-and-held": json.dumps({**published_row, "wos": ["item"]}),
        "published-other": json.dumps({**published_row, "wos": ["other"]}),
        "published-malformed-line": "{not json",
        "published-longer-name": json.dumps({**published_row, "wos": ["item-2"]}),
        "published-malformed-then-wos": "{not json\n" + json.dumps({**published_row, "wos": ["item"]}),
    }
    if state in published:
        runtime_session.ports.files.write_text(tmp_path / "land" / "v55-published.jsonl", published[state] + "\n")
    local = f"a {branch}\n"
    backup = f"a refs/backup/{branch}\n"
    worktrees = ""
    if state not in {"integration", "landing", "lab-integration", "lab-landing"}:
        backup += "b refs/backup/wo/z/orphan\n"
        for name in ("item", "orphan"):
            record = {"wo": name, "zone": "z", "tree": f"/fixture/{name}",
                      "branch": f"wo/z/{name}", "tip": "a"}
            if state in {"live", "live-and-retired", "published-and-live"}:
                runtime_session.ports.files.write_text(wo_dir / f"{name}.json", json.dumps(record))
            if state in {"landed", "held-landed-and-retired"}:
                landed = {**record, "landed_commit": "c", "landed_at": "2026-01-01T00:00:00-06:00"}
                if state == "held-landed-and-retired":
                    landed["held"] = {"because": "review", "at": "2026-01-01T00:00:00-06:00"}
                runtime_session.ports.files.write_text(wo_dir / f"{name}.landed.json", json.dumps(landed))
            if state in {"held", "retired", "live-and-retired", "held-landed-and-retired", "published-and-held",
                         "malformed-landed-and-retired", "not-a-dict-landed-and-retired"}:
                retired = {**record, "retired": "2026-01-01T00:00:00-06:00"}
                if state in {"held", "published-and-held"}:
                    retired["held"] = {"because": "review", "at": "2026-01-01T00:00:00-06:00"}
                runtime_session.ports.files.write_text(wo_dir / f"{name}.retired.json", json.dumps(retired))
            if state == "malformed-retired":
                runtime_session.ports.files.write_text(wo_dir / f"{name}.retired.json", "{not json")
            if state in {"malformed-landed", "malformed-landed-and-retired"}:
                runtime_session.ports.files.write_text(wo_dir / f"{name}.landed.json", "{not json")
            if state == "not-a-dict-retired":
                runtime_session.ports.files.write_text(wo_dir / f"{name}.retired.json", "[]")
            if state == "not-a-dict-landed-and-retired":
                runtime_session.ports.files.write_text(wo_dir / f"{name}.landed.json", "[]")
        if state == "retired":
            worktrees = f"worktree /fixture\nbranch refs/heads/{branch}\n\n"
    branch_git(local, f"a refs/heads/{branch}\n", backup, worktrees=worktrees)
    t = team({"land": {"enabled": True, "landing": "landing"}}, tmp_path)
    t.lab = lab
    t.root = tmp_path
    result = runtime_session.branch_leftovers(t, {"lanes": {}})
    assert result[0] == expected_local
    assert result[1] == expected_remote
