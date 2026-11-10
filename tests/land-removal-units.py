#!/opt/homebrew/bin/python3 -u
"""Isolated landing decisions: checked entries, no review prerequisite, and unlimited waits."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

HOME = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("cl", str(HOME / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl", loader)
cl = importlib.util.module_from_spec(spec)
loader.exec_module(cl)


def test_runner_waits_for_every_job_without_a_limit() -> None:
    jobs = [Mock(returncode=0), Mock(returncode=1), Mock(returncode=0)]
    jobs[0].communicate.return_value = ("checked",)
    jobs[1].communicate.return_value = ("wrong answer",)
    jobs[2].communicate.return_value = ("tested",)
    with patch.object(cl.subprocess, "Popen", side_effect=jobs) as start, \
            patch.object(cl.time, "time", return_value=100):
        ok, lines = cl.run_steps(Path("tree"), [("type check", "check"), ("tests A", "a"), ("tests B", "b")], {})
    assert ok is False
    assert lines == ["PASS type check (0 s)", "FAIL tests A (0 s)", "  | wrong answer", "PASS tests B (0 s)"]
    assert [call.args[0] for call in start.call_args_list] == ["check", "a", "b"]
    for job in jobs:
        job.communicate.assert_called_once_with()
        job.kill.assert_not_called()
        job.terminate.assert_not_called()


def test_queue_skips_held_entries_and_needs_no_review() -> None:
    with tempfile.TemporaryDirectory(prefix="land-ready-unit-") as tmp:
        directory = Path(tmp)
        (directory / "queue").mkdir()
        for filename, wo, hold in (("03-new.json", "new", False), ("01-held.json", "held", True),
                                   ("02-old.json", "old", False)):
            (directory / "queue" / filename).write_text(json.dumps({"wo": wo, "wos": [wo], "hold": hold}))
        team = SimpleNamespace(dir=directory)
        with contextlib.ExitStack() as stack:
            for name in ("prune_queue", "features_due", "results_watch", "clean_idle"):
                stack.enter_context(patch.object(cl, name))
            stack.enter_context(patch.object(cl, "halted", return_value=False))
            stack.enter_context(patch.object(cl, "Lock", side_effect=lambda team: contextlib.nullcontext()))
            land = stack.enter_context(patch.object(cl, "land_entry"))
            cl.cmd_queue_run(team, SimpleNamespace(once=True))
            land.assert_called_once_with(team, directory / "queue" / "02-old.json")


def test_queue_runner_merges_one_entry_at_a_time_until_idle() -> None:
    team = SimpleNamespace(c=lambda key, default: default)
    first, second = Mock(), Mock()
    first.read_text.return_value = second.read_text.return_value = '{}'
    with contextlib.ExitStack() as stack:
        for name in ("prune_queue", "features_due", "results_watch", "clean_idle"):
            stack.enter_context(patch.object(cl, name))
        stack.enter_context(patch.object(cl, "halted", return_value=False))
        stack.enter_context(patch.object(cl, "Lock", side_effect=lambda team: contextlib.nullcontext()))
        stack.enter_context(patch.object(cl, "entries", side_effect=[[first, second], [second], []]))
        stack.enter_context(patch.object(cl.time, "time", return_value=100))
        idle = stack.enter_context(patch.object(cl.time, "sleep", side_effect=RuntimeError("idle")))
        land = stack.enter_context(patch.object(cl, "land_entry"))
        try:
            cl.cmd_queue_run(team, SimpleNamespace(once=False))
        except RuntimeError as exc:
            assert str(exc) == "idle"
        else:
            raise AssertionError("runner did not reach its idle poll")
        assert [call.args[1] for call in land.call_args_list] == [first, second]
        idle.assert_called_once_with(15)


def test_public_api_and_security_changes_queue_without_review() -> None:
    with tempfile.TemporaryDirectory(prefix="land-submit-unit-") as tmp:
        directory = Path(tmp)
        (directory / "queue").mkdir()
        rec = {"wo": "api", "zone": "orc", "tree": "tree"}
        team = SimpleNamespace(dir=directory, repo=Path("repo"), integration="integration", wo=lambda wo: rec,
                               zones={}, c=lambda key, default: default, save_wo=Mock(), notify=Mock())
        with contextlib.ExitStack() as stack:
            collaborators = {"entry_path": None, "check_work_order": ["A/auth/store.rs"], "current_units": True,
                             "changed_files": ["A/auth/store.rs"], "reach": ["A", "B"],
                             "check_integration": ["A", "B"], "interface_changes": {"open": ["B"]},
                             "api_delta": {"removed": ["fn open"], "changed": [], "added": []},
                             "out": "tip", "now": "queued-time", "tag_wo": None,
                             "git": SimpleNamespace(returncode=0)}
            for name, result in collaborators.items():
                stack.enter_context(patch.object(cl, name, return_value=result))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            cl.cmd_land(team, SimpleNamespace(wo="api", with_=[], untested=False))
        entry = json.loads(next((directory / "queue").iterdir()).read_text())
        assert entry == {"wos": ["api"], "wo": "api", "tip": "tip", "base": "tip", "zones": ["A", "B"],
                         "queued": "queued-time", "state": "waiting"}
        assert rec["api"]["removed"] == ["fn open"]
        assert not {"blocking", "perkins", "review"} & rec.keys()
        assert [call.args[1] for call in team.notify.call_args_list] == ["NOTE"]
        assert team.notify.call_args.args[0] == "Coord-B"


def test_feature_records_review_after() -> None:
    team = SimpleNamespace(cfg={"review_after": {"enabled": True}})
    rec = {"wo": "api", "zone": "A", "landed_commit": "landed-hash"}
    with patch.object(cl, "load_feature", return_value={"feature": "api", "landed": []}), \
            patch.object(cl, "save_feature") as save, patch.object(cl, "features_due"), \
            patch.object(cl, "now", return_value="landed-time"):
        cl.after_landing(team, [rec])
    assert save.call_args.args[1]["landed"] == [{"wo": "api", "zone": "A", "hash": "landed-hash",
                                                "time": "landed-time", "review": "after"}]


def test_team_environment_does_not_inherit_test_time_limits() -> None:
    team = SimpleNamespace(root=Path("root"), dir=Path("land"), manifest=Path("team.toml"), cfg={},
                           m={"env": {"TMPDIR": "scratch"}})
    with patch.dict(os.environ, {"ZONE_TEST_FLAGS": "--timeout 1", "ZONE_TEST_ONE_FLAGS": "--timeout 2"}, clear=True):
        env = cl.team_env(team)
    assert "ZONE_TEST_FLAGS" not in env
    assert "ZONE_TEST_ONE_FLAGS" not in env
    assert env["GROUP"] == "unit"
    assert env["CODETEAM_TEST_GROUP"] == "unit"
    assert env["ZONE_JOB_WAIT"] == "0"


def test_alpha_suite_has_no_runtime_limit() -> None:
    with tempfile.TemporaryDirectory(prefix="land-alpha-unit-") as tmp:
        team = SimpleNamespace(repo=Path("repo"), dir=Path(tmp), zones={})
        config = {"host": "alpha", "path": "clone", "suite": "tests", "toolchain": ["echo toolchain"]}
        with patch.object(cl, "git", return_value=SimpleNamespace(returncode=0)), \
                patch.object(cl, "toolchain_fp", return_value="fp"), \
                patch.object(cl, "ssh", return_value=SimpleNamespace(stdout='{"hash":"hash","result":"pass"}')) as ssh:
            result = cl.alpha_check(team, config, "hash")
        assert result["result"] == "pass"
        assert ssh.call_args.kwargs == {}
        assert ssh.call_args.args[1] == ("cd clone && LAND_KEEP='' CODETEAM_TEST_GROUP=integration "
                                         "~/bin/land-check hash tests 'echo toolchain' fp")


def test_hung_job_fails_even_with_a_success_exit() -> None:
    job = Mock(returncode=0)
    job.communicate.return_value = ("progress\nzone-test: HUNG\n",)
    with patch.object(cl.subprocess, "Popen", return_value=job), patch.object(cl.time, "time", return_value=0):
        ok, lines = cl.run_steps("tree", [("tests A", "test")], {})
    assert ok is False
    assert lines == ["HUNG tests A (0 s)", "  | progress", "  | zone-test: HUNG"]


def test_current_unit_evidence_ignores_group_and_stale_records() -> None:
    records = [{"result": "PASS", "current": True, "key": "one A"},
               {"result": "HUNG", "current": False, "key": "one A"},
               {"result": "FAIL", "current": True, "key": "one A test-group=integration"}]
    assert cl.unit_record_passes(records, lambda rec: rec["current"]) is True
    assert cl.unit_record_passes([{"result": "HUNG", "current": True}], lambda rec: rec["current"]) is False


def test_docs_overlap_does_not_require_recheck() -> None:
    assert cl.overlapping({"a": ["src/a"]}, [("guide", ["src/a/guide.md"]), ("sibling", ["src/ab/x.py"])],
                          ["a"], [".md"]) == []


for test in (test_alpha_suite_has_no_runtime_limit, test_runner_waits_for_every_job_without_a_limit,
             test_queue_skips_held_entries_and_needs_no_review, test_queue_runner_merges_one_entry_at_a_time_until_idle,
             test_public_api_and_security_changes_queue_without_review, test_feature_records_review_after,
             test_team_environment_does_not_inherit_test_time_limits, test_hung_job_fails_even_with_a_success_exit,
             test_current_unit_evidence_ignores_group_and_stale_records, test_docs_overlap_does_not_require_recheck):
    test()
    print(f"  PASS {test.__name__}")
print("all passed")
sys.exit(0)
