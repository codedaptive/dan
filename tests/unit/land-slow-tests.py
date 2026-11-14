#!/opt/homebrew/bin/python3 -u
"""R-26 (Bob, 2026-11-14): the 15 minutes a landing's tests may take are their run time, not their build-queue wait.
Over it is a flag on the record, a NOTE and one follow-up per zone, closed by --fixes slow#N; never a hold (D463).
Each test uses fakes for git, notify and the clock."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("cl_slow", os.environ.get("CODETEAM_LAND", str(ROOT / "bin" / "codeteam-land")))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_at(path):
    return SimpleNamespace(dir=path, manifest="team.toml", zones={"cli": ["bin"], "forge": ["forge"]},
                           m={"assistants": [{"name": "Designer", "role": "designer"}]},
                           c=lambda key, default: "Orchestrator", notify=Mock(), log=Mock(),
                           save_wo=Mock(), repo=path, integration="integration")


def flag():
    return {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 200.0},
        {"step": "unit tests (tests/unit)", "run_s": 360.0, "queued_s": 0.0}]}


def rows():
    return [{"step": "tests cli (bin)", "result": "pass", "seconds": 800.0, "queued": 200},
            {"step": "unit tests (tests/unit)", "result": "pass", "seconds": 360.0}]


def note(head, stage, suffix):
    return (f"SLOW TESTS {head}: {stage} tests ran 16.0 min of run time (build-queue wait excluded; "
            "R-26 limit 15); slowest: tests cli (bin) 10.0 min, unit tests (tests/unit) 6.0 min; "
            f"{suffix}; a flag, not a hold.")


def request(wo="w1", stage=2, commit="abcdefghij", zone="cli", ident="slow#1"):
    return (f"SLOW TESTS FOLLOW-UP {ident} | zone {zone} | ran in {wo} at Stage {stage}, commit {commit} | "
            "tests ran 16.0 min of run time (R-26 limit 15) | slowest: tests cli (bin) 10.0 min, "
            "unit tests (tests/unit) 6.0 min. Route it as a work order: find why these tests take that long "
            "and write it up in a report; the team's designer reviews it and takes it to Bob if it needs a rule "
            f"change. Land it with codeteam-land team.toml land <wo> --fixes {ident}, which closes the follow-up. "
            "Nothing is held.")


def test_step_run_seconds():
    assert cl.step_run_seconds({"seconds": 10.0}) == 10.0
    assert cl.step_run_seconds({"seconds": 10.0, "queued": None}) == 10.0
    assert cl.step_run_seconds({"seconds": 10.0, "queued": 3.0}) == 7.0
    assert cl.step_run_seconds({"seconds": 10.0, "queued": 11.0}) == 0.0


def test_is_test_step():
    for name in ("tests cli (bin)", "tests forge (its lane's test)", "unit tests (tests/unit)",
                 "integration tests (tests/integration)"):
        assert cl.is_test_step(name), name
    for name in ("type check", "repo gates", "compile cli (bin)", "committed lock files current"):
        assert not cl.is_test_step(name), name


def test_step_owner():
    team = team_at(Path("/unused"))
    with patch.object(cl, "zone_of_file", side_effect=lambda team, folder: {"bin": "cli"}.get(folder)):
        assert cl.step_owner(team, "tests cli (bin)") == "cli"
        assert cl.step_owner(team, "unit tests (bin)") == "cli"
        assert cl.step_owner(team, "unit tests (tests/unit)") == "orc"


def test_slow_tests_threshold_and_queue_exclusion():
    assert cl.slow_tests_flag([{"step": "tests cli (bin)", "seconds": 900.0}]) is None
    assert cl.slow_tests_flag([{"step": "tests cli (bin)", "seconds": 1000.0, "queued": 200}]) is None
    assert cl.slow_tests_flag([{"step": "type check", "seconds": 2000}]) is None
    assert cl.slow_tests_flag([{"name": "tests cli (bin)", "seconds": 900.1}]) == {
        "total_s": 900.1, "limit_s": 900,
        "steps": [{"step": "tests cli (bin)", "run_s": 900.1, "queued_s": 0.0}]}


def test_slow_tests_flag_orders_and_records_all_test_steps():
    assert cl.slow_tests_flag([rows()[1], {"step": "repo gates", "seconds": 5000}, rows()[0]]) == flag()


def test_slow_tests_flag_preserves_input_order_for_ties():
    assert cl.slow_tests_flag([
        {"step": "tests forge (forge)", "seconds": 500.0},
        {"step": "tests cli (bin)", "seconds": 500.0},
    ]) == {"total_s": 1000.0, "limit_s": 900, "steps": [
        {"step": "tests forge (forge)", "run_s": 500.0, "queued_s": 0.0},
        {"step": "tests cli (bin)", "run_s": 500.0, "queued_s": 0.0},
    ]}


def test_slow_followups_open_deduplicate_and_sequence():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); source = {"wo": "w1", "stage": 2, "commit": "abcdefghijk"}
        entry, opened = cl.open_slow_followup(team, flag(), source, "NOW")
        assert opened and entry == {"id": "slow#1", "zone": "cli", "opened": "NOW", "from": source,
                                    "total_s": 960.0, "steps": flag()["steps"], "state": "open",
                                    "closed": None, "closed_by": None}
        again, opened = cl.open_slow_followup(team, flag(), source, "LATER")
        assert not opened and again == entry
        other = {"total_s": 960.0, "limit_s": 900, "steps": [
            {"step": "tests forge (forge)", "run_s": 960.0, "queued_s": 0.0}]}
        second, opened = cl.open_slow_followup(team, other, source, "LATER")
        assert opened and second["id"] == "slow#2" and second["zone"] == "forge"
        assert json.loads((team.dir / "slow-tests.json").read_text()) == [entry, second]


def test_report_slow_tests_notifies_and_deduplicates():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); source = {"wo": "w1", "stage": 2, "commit": "abcdefghijk"}
        with patch.object(cl, "now", return_value="NOW"):
            cl.report_slow_tests(team, flag(), "w1", "Stage 2", source)
            cl.report_slow_tests(team, flag(), "w1", "Stage 2", source)
        assert team.notify.call_args_list == [
            call("Coord-cli", "REQUEST", request()),
            call("Orchestrator", "NOTE", note("w1", "Stage 2", "follow-up slow#1 opened for zone cli")),
            call("Orchestrator", "NOTE", note("w1", "Stage 2", "follow-up slow#1 is already open for zone cli"))]


def test_orc_followup_goes_to_orchestrator():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); f = {"total_s": 901.0, "limit_s": 900, "steps": [
            {"step": "unit tests (tests/unit)", "run_s": 901.0, "queued_s": 0.0}]}
        with patch.object(cl, "now", return_value="NOW"):
            cl.report_slow_tests(team, f, "w1", "Stage 2", {"wo": "w1", "stage": 2, "commit": "abcdefghijk"})
        assert team.notify.call_args_list[0] == call("Orchestrator", "REQUEST",
            "SLOW TESTS FOLLOW-UP slow#1 | zone orc | ran in w1 at Stage 2, commit abcdefghij | "
            "tests ran 15.0 min of run time (R-26 limit 15) | slowest: unit tests (tests/unit) 15.0 min. "
            "Route it as a work order: find why these tests take that long and write it up in a report; "
            "the team's designer reviews it and takes it to Bob if it needs a rule change. Land it with "
            "codeteam-land team.toml land <wo> --fixes slow#1, which closes the follow-up. Nothing is held.")


def stage2_records(stage_rows, old=True):
    return [{"wo": wo, "tree": f"tree{n}", "stage2": stage_rows} | ({"slow_tests": {"old": True}} if old else {})
            for n, wo in ((1, "w1"), (2, "w2"))]


def run_stage2(team, records, check=(["cli"], ["cli"])):
    """check_and_queue over the two records; check is check_combined_members' answer, or the exception it raises."""
    with contextlib.ExitStack() as stack:
        for name, value in {"checked_members": [(r, None) for r in records], "out": "abcdefghijk",
                            "merge_checked_base": None, "changed_files": [], "own_base": "base", "now": "NOW",
                            "queue_notices": None, "queue_entry": {"review": "pending"},
                            "stage3_request": "review"}.items():
            stack.enter_context(patch.object(cl, name, return_value=value))
        stack.enter_context(patch.object(cl, "check_combined_members",
                                         **({"side_effect": check} if isinstance(check, BaseException) else {"return_value": check})))
        stack.enter_context(patch.object(cl, "Lock", return_value=contextlib.nullcontext()))
        queue = stack.enter_context(patch.object(cl, "queue_stage3", return_value={"Reviewer": ["w1"]}))
        with contextlib.redirect_stdout(io.StringIO()):
            cl.check_and_queue(team, SimpleNamespace(wo="w1"), ["w1", "w2"])
        queue.assert_called_once_with(team, records, {"review": "pending"}, "NOW")
    return records


def test_stage2_saves_flag_and_still_queues():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); records = run_stage2(team, stage2_records(rows()))
        assert all(r["slow_tests"] == flag() for r in records)
        assert team.save_wo.call_count == 2
        assert team.notify.call_args_list == [call("Reviewer", "REQUEST", "review"),
            call("Coord-cli", "REQUEST", request()),
            call("Orchestrator", "NOTE", note("w1, w2", "Stage 2", "follow-up slow#1 opened for zone cli"))]


def test_stage2_under_limit_removes_old_flag_and_queues_without_slow_notices():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); records = run_stage2(team, stage2_records([{"step": "tests cli (bin)", "seconds": 900}]))
        assert all("slow_tests" not in r for r in records)
        assert team.notify.call_args_list == [call("Reviewer", "REQUEST", "review")]


def test_a_new_land_attempt_drops_the_last_attempts_flag():
    # R-26: a flag describes one attempt's Stage 2; a later attempt that fails must not keep an earlier one's flag.
    saved = {}
    team = SimpleNamespace(wo=lambda wo: {"wo": wo, "tree": "t", "slow_tests": {"old": True}},
                           save_wo=lambda rec: saved.update({rec["wo"]: dict(rec)}))
    with patch.object(cl, "entry_path", return_value=None), patch.object(cl, "put_back_set_merge"), \
            patch.object(cl, "check_work_order", side_effect=SystemExit(3)):
        try:
            cl.checked_members(team, ["w1"])
        except SystemExit:
            pass
    assert saved == {"w1": {"wo": "w1", "tree": "t", "stage2": []}}


def test_stage2_not_passed_flags_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); records = stage2_records(rows(), old=False)
        try:
            run_stage2(team, records, SystemExit(3))
        except SystemExit as ex:
            assert ex.code == 3
        else:
            raise AssertionError("a failed Stage 2 was queued")
        assert team.notify.call_args_list == []
        assert not (team.dir / "slow-tests.json").exists()
        assert all("slow_tests" not in r for r in records)


def test_notices_name_only_the_three_slowest_steps():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); f = {"total_s": 1080.0, "limit_s": 900, "steps": [
            {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 0.0},
            {"step": "unit tests (tests/unit)", "run_s": 300.0, "queued_s": 0.0},
            {"step": "tests forge (forge)", "run_s": 120.0, "queued_s": 0.0},
            {"step": "integration tests (tests/integration)", "run_s": 60.0, "queued_s": 0.0}]}
        with patch.object(cl, "now", return_value="NOW"):
            cl.report_slow_tests(team, f, "w1", "Stage 2", {"wo": "w1", "stage": 2, "commit": "abcdefghijk"})
        assert team.notify.call_args_list == [
            call("Coord-cli", "REQUEST",
                 "SLOW TESTS FOLLOW-UP slow#1 | zone cli | ran in w1 at Stage 2, commit abcdefghij | "
                 "tests ran 18.0 min of run time (R-26 limit 15) | slowest: tests cli (bin) 10.0 min, "
                 "unit tests (tests/unit) 5.0 min, tests forge (forge) 2.0 min. Route it as a work order: find why "
                 "these tests take that long and write it up in a report; the team's designer reviews it and takes "
                 "it to Bob if it needs a rule change. Land it with codeteam-land team.toml land <wo> --fixes "
                 "slow#1, which closes the follow-up. Nothing is held."),
            call("Orchestrator", "NOTE",
                 "SLOW TESTS w1: Stage 2 tests ran 18.0 min of run time (build-queue wait excluded; R-26 limit 15); "
                 "slowest: tests cli (bin) 10.0 min, unit tests (tests/unit) 5.0 min, tests forge (forge) 2.0 min; "
                 "follow-up slow#1 opened for zone cli; a flag, not a hold.")]


def run_recheck(team, outcome):
    row = {"wo": "w1", "M": "abcdefghijk", "overlapping": [], "zones": ["cli"]}
    results = [{"name": "tests cli (bin)", "outcome": outcome, "seconds": 800.0, "queued": 200},
               {"name": "unit tests (tests/unit)", "outcome": "PASS", "seconds": 360.0}]
    with contextlib.ExitStack() as stack:
        for name, value in {"itest_checkout": "tree", "recheck_steps": ([], ["test"]), "team_env": {},
                            "keep_recheck_logs": None, "landed_rec": {}, "now": "NOW"}.items():
            stack.enter_context(patch.object(cl, name, return_value=value))
        stack.enter_context(patch.object(cl, "step_results", side_effect=[[], results]))
        apply = stack.enter_context(patch.object(cl, "apply_recheck_findings"))
        complete = stack.enter_context(patch.object(cl, "complete_recheck"))
        result = cl.recheck_one(team, row)
    return row, result, apply, complete


def check_recheck(outcome):
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); row, result, apply, complete = run_recheck(team, outcome)
        expected = [{"name": "tests cli (bin)", "result": outcome.lower(), "seconds": 800.0, "queued": 200},
                    {"name": "unit tests (tests/unit)", "result": "pass", "seconds": 360.0}]
        assert result["tests"] == expected and result["slow_tests"] == flag()
        assert json.loads((team.dir / "integration-results.jsonl").read_text()) == result
        apply.assert_called_once_with(team, row, {}, expected, "NOW")
        complete.assert_called_once_with(team, row, "NOW")
        assert team.notify.call_args_list == [call("Coord-cli", "REQUEST", request(stage=5)),
            call("Orchestrator", "NOTE", note("w1 recheck at M abcdefghij", "Stage 5", "follow-up slow#1 opened for zone cli"))]


def test_recheck_pass_flags_without_changing_results():
    check_recheck("PASS")


def test_recheck_failure_flags_without_changing_results():
    check_recheck("FAIL")


def test_recheck_survives_a_followup_error():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        with patch.object(cl, "open_slow_followup", side_effect=OSError("disk")):
            row, result, apply, complete = run_recheck(team, "PASS")
        assert result["slow_tests"] == flag()
        apply.assert_called_once()
        complete.assert_called_once_with(team, row, "NOW")
        assert team.log.call_args_list == [call({"time": "NOW", "slow_tests_error": "OSError: disk"})]
        assert team.notify.call_args_list == []


def test_tag_open_slow_id_without_finding():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); (team.dir / "slow-tests.json").write_text(json.dumps([{"id": "slow#1", "state": "open"}]))
        rec = {}; cl.tag_wo(team, rec, None, ["slow#1"])
        assert rec == {"slow_fixes": ["slow#1"]}
        assert not (team.dir / "findings" / "slow.json").exists()


def test_tag_unknown_slow_id_refused():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); rec = {}; err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                cl.tag_wo(team, rec, None, ["slow#9"])
        except SystemExit:
            pass
        else:
            raise AssertionError("unknown follow-up accepted")
        assert err.getvalue() == f"--fixes slow#9: no open slow-tests follow-up slow#9 ({tmp}/slow-tests.json)\n"
        assert rec == {} and not (team.dir / "findings" / "slow.json").exists()


def test_tag_closed_slow_id_refused():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); (team.dir / "slow-tests.json").write_text(json.dumps([{"id": "slow#1", "state": "closed"}]))
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                cl.tag_wo(team, {}, None, ["slow#1"])
        except SystemExit:
            pass
        else:
            raise AssertionError("closed follow-up accepted")
        assert err.getvalue() == f"--fixes slow#1: no open slow-tests follow-up slow#1 ({tmp}/slow-tests.json)\n"
        assert not (team.dir / "findings" / "slow.json").exists()


def test_cmd_wo_tag_prints_slow_fixes():
    team = team_at(Path("/unused")); rec = {"wo": "w1", "fixes": ["w1#1"], "slow_fixes": ["slow#1"]}; team.wo = Mock(return_value=rec)
    output = io.StringIO()
    with patch.object(cl, "tag_wo"), contextlib.redirect_stdout(output):
        cl.cmd_wo_tag(team, SimpleNamespace(wo="w1", feature=None, fixes=[]))
    assert output.getvalue() == "w1: feature w1; fixes w1#1, slow#1\n"


def check_bookkeeping(recheck, designer):
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        if not designer:
            team.m["assistants"] = []
        path = team.dir / "slow-tests.json"
        path.write_text(json.dumps([{"id": "slow#1", "zone": "cli", "state": "open", "closed": None, "closed_by": None}]))
        with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"):
            cl.member_bookkeeping(team, {"wo": "w1", "slow_fixes": ["slow#1"]}, {"recheck": recheck})
        assert json.loads(path.read_text()) == [{"id": "slow#1", "zone": "cli", "state": "closed", "closed": "NOW", "closed_by": "w1"}]
        team.notify.assert_called_once_with("Designer" if designer else "Orchestrator", "NOTE",
            "slow#1's report landed in w1: review it and take it to Bob if it needs a rule change")


def test_bookkeeping_closes_rechecked_followup_for_designer():
    check_bookkeeping(True, True)


def test_bookkeeping_closes_nonrechecked_followup_for_orchestrator():
    check_bookkeeping(False, False)


def test_bookkeeping_survives_a_close_error():
    team = team_at(Path("/unused"))
    with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"), \
            patch.object(cl, "close_slow_followups", side_effect=OSError("disk")):
        cl.member_bookkeeping(team, {"wo": "w1", "slow_fixes": ["slow#1"]}, {"recheck": False})
    assert team.log.call_args_list == [call({"time": "NOW", "wos": ["w1"], "slow_tests_error": "OSError: disk"})]


def test_set_sharing_a_slow_id_closes_it_once():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); path = team.dir / "slow-tests.json"
        path.write_text(json.dumps([{"id": "slow#1", "zone": "cli", "state": "open", "closed": None, "closed_by": None}]))
        with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"):
            for wo in ("w1", "w2"):
                cl.member_bookkeeping(team, {"wo": wo, "slow_fixes": ["slow#1"]}, {"recheck": True})
        assert json.loads(path.read_text()) == [{"id": "slow#1", "zone": "cli", "state": "closed", "closed": "NOW", "closed_by": "w1"}]
        team.notify.assert_called_once_with("Designer", "NOTE",
            "slow#1's report landed in w1: review it and take it to Bob if it needs a rule change")


def test_slow_fix_does_not_close_stage7_finding():
    # A slow id carried through --fixes and a rechecked Stage 4 landing never closes a test finding, never lands in
    # rec["fixes"] and never reaches the findings files, so Stage 7 still blocks the open finding.
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); directory = team.dir / "findings"; directory.mkdir()
        (directory / "w1.json").write_text(json.dumps([{"id": "w1#1", "state": "open", "test": "test_one", "commits": ["C"]}]))
        (team.dir / "slow-tests.json").write_text(json.dumps([{"id": "slow#1", "zone": "cli", "state": "open",
                                                               "closed": None, "closed_by": None}]))
        rec = {"wo": "w2"}
        cl.tag_wo(team, rec, None, ["slow#1"])
        with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"):
            cl.member_bookkeeping(team, rec, {"recheck": True})
        assert "fixes" not in rec and rec["slow_fixes"] == ["slow#1"]
        assert cl.unfixed_failures("C", cl.all_findings(team), {"w2": "C"}, lambda a, b: False) == ["w1#1"]
        assert sorted(p.name for p in directory.glob("*.json")) == ["w1.json"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("all passed")
