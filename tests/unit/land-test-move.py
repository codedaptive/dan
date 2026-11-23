#!/usr/bin/env python3
"""Stage 2 test-move wiring, with the landing dependencies faked."""
import contextlib
import importlib
import io
import sys
import pytest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_test_move", run={"stdout": "", "stderr": "", "returncode": 0})

INTEGRATION = "test-move: no build; the moved tests run in the integration step"
VALIDATION = "test-move: no build; the moved tests run at Stage 6"


def move(group):
    path = f"A/tests/{group}/test_x.py"
    return {"path": path, "from": "A/tests/unit/test_x.py", "to": path, "group": group}


def record(wo, group):
    return {"wo": wo, "zone": "A", "tree": "/fake", "moved_tests": [move(group)]}


def stamp(members):
    with patch.object(cl, "queue_notices"):
        return cl.stamp_members(Mock(), SimpleNamespace(), members, [r["wo"] for r, _ in members], [], [], None, 0)


@pytest.mark.parametrize("members,label,no_build", [
    ([(record("a", "validation"), "test-move"), (record("b", "integration"), "test-move")], INTEGRATION,
     [VALIDATION, INTEGRATION]),
    ([(record("a", "validation"), "test-move")], VALIDATION, [VALIDATION]),
    ([({"wo": "a"}, "comment-only"), (record("b", "integration"), "test-move")], INTEGRATION, None),
    ([({"wo": "a", "no_build": "stale"}, None), (record("b", "integration"), "test-move")], None, [None, None]),
], ids=["mixed-groups", "validation-only", "comment-and-move", "building-member"])
def test_stamp_label(members, label, no_build):
    assert (stamp(members) or None) == label
    if no_build is not None:
        assert [rec.get("no_build") for rec, _ in members] == no_build


def test_checked_members_drops_stale_moves():
    rec = record("a", "integration")
    team = Mock(m={})
    team.wo.return_value = rec
    with contextlib.ExitStack() as stack:
        for name, value in {"_refuse_unlandable_set": None, "put_back_set_merge": None,
                            "carried_check": None, "check_work_order": [], "no_build_kind": "docs-only"}.items():
            stack.enter_context(patch.object(cl, name, return_value=value))
        cl.checked_members(team, ["a"])
    assert "moved_tests" not in rec


def queue(group, owners):
    rec = record("a", group)
    team = Mock(repo=Path("/fake"), integration="integration", zones={})
    saved = []
    with contextlib.ExitStack() as stack:
        replacements = {"checked_members": [(rec, "test-move")], "out": "tip", "merge_checked_base": None,
                        "changed_files": [move(group)["path"]], "own_base": "base",
                        "check_combined_members": ([], []), "slow_tests_flag": None, "now": "now",
                        "test_run_s": 0, "queue_notices": None, "longest_owners": owners,
                        "queue_stage3": {}, "report_slow_tests": None}
        for name, value in replacements.items():
            stack.enter_context(patch.object(cl, name, return_value=value))
        stack.enter_context(patch.object(cl, "Lock", return_value=contextlib.nullcontext()))
        stack.enter_context(patch.object(cl, "queue_stage3", side_effect=lambda team, recs, entry, queued: saved.append(entry) or {}))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            cl.check_and_queue(team, SimpleNamespace(wo="a"), ["a"])
    return saved[0], output.getvalue()


@pytest.mark.parametrize("group,owners,zones,label", [
    ("integration", {"B"}, ["B"], INTEGRATION),
    ("integration", {"B", "C"}, ["B", "C"], INTEGRATION),
    ("integration", set(), ["A"], None),
    ("validation", set(), [], VALIDATION),
], ids=["owned", "tied", "fallback", "validation"])
def test_move_queue(group, owners, zones, label):
    entry, output = queue(group, owners)
    if group == "integration":
        assert entry.get("integration") == "owed"
    else:
        assert "integration" not in entry
    assert entry["zones"] == zones
    if owners:
        assert entry["files"] == ["A/tests/integration/test_x.py"]
    if label is not None:
        assert f"Stage 2 passed ({label})" in output


def test_stage3_request_explains_misfiled_tests():
    team = SimpleNamespace(repo=Path("/fake"), landing="landing", manifest="team.toml")
    with patch.object(cl, "landed_refs", return_value=[]):
        text = cl.stage3_request(team, []).lower()
    assert "wrong group" in text and "unit" in text and "finding" in text and "doc-fix" in text
    assert "is moved with doc-fix" in text
    assert "a move into unit is filed as a finding" in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
