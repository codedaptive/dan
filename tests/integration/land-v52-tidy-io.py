#!/opt/homebrew/bin/python3 -u
"""Review notices through verdict CLI, stage records, team environment and real feature-save locks."""
import contextlib
import io
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


@pytest.mark.parametrize("has_line,after,tokens", [
    (True, "make public-docs", ("make public-docs",)),
    (False, None, ("changelog/w1.md",)),
], ids=["published-entry-command", "missing-entry-path"])
def test_review_verdict_names_actionable_changelog_fields(has_line, after, tokens, tidy):
    output, ledger = tidy.notice(has_line, after)
    assert all(token in output for token in tokens)
    if not has_line:
        assert ledger in output


@pytest.mark.parametrize("results,summaries,expected,marker,absent,recipient", [
    ([{"name": "unit A", "outcome": "FAIL", "seconds": 3.04, "tail": ["[Errno 28]"], "stopped_by": "disk"},
      {"name": "unit B", "outcome": "FAIL", "seconds": 1.0, "tail": ["assert 3 == 4"]}],
     ["FAIL unit A (3 s)", "FAIL unit B (1 s)"],
     [{"step": "unit A", "result": "disk", "seconds": 3.0, "group": "unit"},
      {"step": "unit B", "result": "fail", "seconds": 1.0, "group": "unit"}], "DISK:", "CACHE:", None),
    ([{"name": "unit A", "outcome": "FAIL", "seconds": 3.04, "tail": ["[#CompilationCaching]"], "stopped_by": "cache"},
      {"name": "unit B", "outcome": "PASS", "seconds": 1.0, "tail": ["ok"]}],
     ["FAIL unit A (3 s)", "PASS unit B (1 s)"],
     [{"step": "unit A", "result": "cache", "seconds": 3.0, "group": "unit"},
      {"step": "unit B", "result": "pass", "seconds": 1.0, "group": "unit"}], "CACHE:", "DISK:",
     "tell your orchestrator"),
], ids=["disk", "compile-cache"])
def test_stage2_steps_distinguishes_resource_stop_from_test_result(results, summaries, expected, marker,
                                                                 absent, recipient, tidy, tmp_path):
    cl, team = tidy.cl, tidy.team
    record = {"wo": "w1", "zone": "A", "tree": str(tmp_path / "no-tree")}
    with patch.object(cl, "run_steps", side_effect=tidy.step_runner(results, summaries)), \
            contextlib.redirect_stdout(io.StringIO()) as output:
        assert cl.stage2_steps(team, record, [("unit A", "a"), ("unit B", "b")], "unit") is False
    assert record["stage2"] == expected
    said = output.getvalue()
    assert marker in said and "unit A" in said and absent not in said
    assert "Orc-" not in said
    if recipient:
        assert recipient in said
    else:
        assert "unit B" not in said.split(marker, 1)[1]


def test_checked_members_puts_each_tree_back_before_it_reads_one(tidy):
    cl, team = tidy.cl, tidy.team
    for wo in ("w1", "w2"):
        team.save_wo({"wo": wo, "zone": "A", "tree": f"/trees/{wo}", "branch": f"wo/A/{wo}"})
    calls = []
    with patch.object(cl, "put_back_set_merge", side_effect=lambda record: calls.append(("put back", record["wo"]))), \
            patch.object(cl, "carried_check", return_value=None), \
            patch.object(cl, "check_work_order", side_effect=lambda team, record, *_:
                         calls.append(("check", record["wo"])) or ["docs/x.md"]):
        cl.checked_members(team, ["w1", "w2"])
    assert calls == [("put back", "w1"), ("put back", "w2"), ("check", "w1"), ("check", "w2")]


@pytest.mark.parametrize("group,override,expected", [
    ("default", False, {"GROUP": "unit", "CODETEAM_TEST_GROUP": "unit", "CODETEAM_LANDING": "1", "PYTHONDONTWRITEBYTECODE": "1"}),
    (None, False, {}),
    ("default", True, {"PYTHONDONTWRITEBYTECODE": ""}),
], ids=["default-unit-landing-no-bytecode", "no-group", "explicit-bytecode"])
def test_team_env(group, override, expected, tidy):
    cl, team = tidy.cl, tidy.team
    if override:
        assert cl.team_env(team)["PYTHONDONTWRITEBYTECODE"] == "1"
        team.m["env"] = {"PYTHONDONTWRITEBYTECODE": ""}
    env = cl.team_env(team, **({} if group == "default" else {"group": group}))
    assert {key: env.get(key) for key in expected} == expected
    if group is None:
        assert "GROUP" not in env


def test_other_owner_feature_save_holds_lock(tidy):
    cl, team = tidy.cl, tidy.team
    cl.save_feature(team, {"feature": "feat", "tagged": True, "done": False, "landed": [], "rounds": [
        {"n": 1, "time": "2026-11-10T09:00:00+00:00", "wos": ["w"], "reviewed": {}},
        {"n": 2, "time": "2026-11-10T13:00:00+00:00", "wos": ["x"], "reviewed": {}}]})
    with patch.dict(os.environ, {"CODETEAM_SESSION": "Nagatha"}):
        seen = tidy.save_locks(lambda: cl.cmd_reviewed(team, SimpleNamespace(feature="feat")))
    assert seen and all(seen)


def test_tag_feature_save_holds_lock(tidy):
    seen = tidy.save_locks(lambda: tidy.cl.tag_wo(tidy.team, {"wo": "w"}, "feat", []))
    assert seen and all(seen)


def test_feature_done_save_holds_lock(tidy):
    seen = tidy.save_locks(lambda: tidy.cl.cmd_feature_done(tidy.team, SimpleNamespace(feature="feat")))
    assert seen and all(seen)


def test_features_due_locked_holds_lock_during_save(tidy):
    cl, team = tidy.cl, tidy.team
    cl.save_feature(team, {"feature": "feat", "tagged": False, "landed": [
        {"wo": "w", "zone": "A", "hash": "h", "time": "2026-01-01T00:00:00"}], "rounds": []})
    seen = tidy.save_locks(lambda: cl.features_due_locked(team))
    assert seen and all(seen)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
