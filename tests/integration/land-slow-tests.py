#!/opt/homebrew/bin/python3 -u
"""Land slow-followup records joined to real locks/files and shared step-output parsing.

Over 150 lines: distinct persisted-state, queue, recheck and real-shell setups keep
separate outcomes; equal-setup recheck/bookkeeping/concurrency cases are table rows.
"""
import json
import os
import sys
from unittest.mock import call, patch

sys.dont_write_bytecode = True
import pytest


def test_slow_followups_open_deduplicate_and_sequence(slow):
    cl, team = slow.cl, slow.team
    source = {"wo": "w1", "stage": 2, "commit": "abcdefghijk"}
    entry, opened = cl.open_slow_followup(team, slow.flag(), source, "NOW", [])
    assert opened and entry == {"id": "slow#1", "zone": "cli", "opened": "NOW", "from": source,
                                "total_s": 960.0, "steps": slow.flag()["steps"], "state": "open",
                                "closed": None, "closed_by": None}
    again, opened = cl.open_slow_followup(team, slow.flag(), source, "LATER", [])
    assert not opened and again == entry
    other = {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests forge (forge)", "run_s": 960.0, "queued_s": 0.0}]}
    second, opened = cl.open_slow_followup(team, other, source, "LATER", [])
    assert opened and second["id"] == "slow#2" and second["zone"] == "forge"
    assert json.loads((team.dir / "slow-tests.json").read_text()) == [entry, second]


def test_landed_report_suppresses_same_slowest_step_for_24_hours(slow):
    cl, team = slow.cl, slow.team
    source = {"wo": "w2", "stage": 5, "commit": "bcdefghijkl"}
    reported = {"id": "slow#1", "zone": "cli", "opened": "2026-11-15T00:58:00-06:00", "from": {"wo": "w1"},
                "total_s": 960.0, "steps": slow.flag()["steps"], "state": "closed",
                "closed": "2026-11-15T01:07:00-06:00", "closed_by": "cli-slow-1-report"}
    (team.dir / "slow-tests.json").write_text(json.dumps([reported]))
    with patch.object(cl, "now", return_value="2026-11-15T02:00:00-06:00"):
        cl.report_slow_tests(team, slow.flag(), "w2", "Stage 5", source, [])
    assert team.notify.call_args_list == [call("Orchestrator", "NOTE", slow.note(
        "w2", "Stage 5", "slow#1", "cli-slow-1-report", "24 h"))]
    assert json.loads((team.dir / "slow-tests.json").read_text()) == [reported | {
        "seen_again": [{"when": "2026-11-15T02:00:00-06:00", "from": source, "total_s": 960.0}]}]
    entry, opened = cl.open_slow_followup(team, slow.flag(), source, "2026-11-16T01:07:01-06:00", [])
    assert opened and entry["id"] == "slow#2"


def test_wide_landing_followup_uses_work_orders_own_zone(slow):
    cl, team = slow.cl, slow.team
    source = {"wo": "w1", "zone": "cli", "stage": 2, "commit": "abcdefghijk"}
    wide = {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests forge (forge)", "run_s": 960.0, "queued_s": 0.0}]}
    entry, opened = cl.open_slow_followup(team, wide, source, "NOW", ["bin/x"])
    assert opened and entry["zone"] == "cli" and entry["from"] == source
    again, opened = cl.open_slow_followup(team, wide, source, "LATER", ["bin/x"])
    assert not opened and again == entry
    own, opened = cl.open_slow_followup(team, wide, source, "LATER", ["forge/y"])
    assert opened and own["id"] == "slow#2" and own["zone"] == "forge"


def test_report_slow_tests_notifies_and_deduplicates(slow):
    cl, team = slow.cl, slow.team
    source = {"wo": "w1", "stage": 2, "commit": "abcdefghijk"}
    with patch.object(cl, "now", return_value="NOW"):
        cl.report_slow_tests(team, slow.flag(), "w1", "Stage 2", source, [])
        cl.report_slow_tests(team, slow.flag(), "w1", "Stage 2", source, [])
    assert team.notify.call_args_list == [
        call("Coord-cli", "REQUEST", slow.request()),
        call("Orchestrator", "NOTE", slow.note("w1", "Stage 2", "slow#1", "opened", "zone cli")),
        call("Orchestrator", "NOTE", slow.note("w1", "Stage 2", "slow#1", "already open", "zone cli"))]


def test_orc_followup_goes_to_orchestrator(slow):
    cl, team = slow.cl, slow.team
    flag = {"total_s": 901.0, "limit_s": 900, "steps": [
        {"step": "unit tests (tests/unit)", "run_s": 901.0, "queued_s": 0.0}]}
    with patch.object(cl, "now", return_value="NOW"):
        cl.report_slow_tests(team, flag, "w1", "Stage 2", {"wo": "w1", "stage": 2, "commit": "abcdefghijk"}, [])
    assert team.notify.call_args_list[0] == call("Orchestrator", "REQUEST", slow.request(
        zone="orc", total="15.0", steps=("unit tests (tests/unit) 15.0 min",)))


def test_stage2_saves_flag_and_still_queues(slow):
    team = slow.team
    records, queue = slow.stage2()
    queue.assert_called_once_with(team, records, {"review": "pending"}, "NOW")
    assert all(record["slow_tests"] == slow.flag() for record in records)
    assert team.save_wo.call_count == 2
    assert team.notify.call_args_list == [call("Reviewer", "REQUEST", "review"),
        call("Coord-cli", "REQUEST", slow.request()),
        call("Orchestrator", "NOTE", slow.note("w1, w2", "Stage 2", "slow#1", "opened", "zone cli"))]


def test_notices_name_only_the_three_slowest_steps(slow):
    cl, team = slow.cl, slow.team
    flag = {"total_s": 1080.0, "limit_s": 900, "steps": [
        {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 0.0},
        {"step": "unit tests (tests/unit)", "run_s": 300.0, "queued_s": 0.0},
        {"step": "tests forge (forge)", "run_s": 120.0, "queued_s": 0.0},
        {"step": "integration tests (tests/integration)", "run_s": 60.0, "queued_s": 0.0}]}
    steps = ("tests cli (bin) 10.0 min", "unit tests (tests/unit) 5.0 min", "tests forge (forge) 2.0 min")
    absent = ("integration tests (tests/integration)",)
    with patch.object(cl, "now", return_value="NOW"):
        cl.report_slow_tests(team, flag, "w1", "Stage 2", {"wo": "w1", "stage": 2, "commit": "abcdefghijk"}, [])
    assert team.notify.call_args_list == [
        call("Coord-cli", "REQUEST", slow.request(total="18.0", steps=steps, absent=absent)),
        call("Orchestrator", "NOTE", slow.note("w1", "Stage 2", "slow#1", "opened", "zone cli",
                                             total="18.0", steps=steps, absent=absent))]


@pytest.mark.parametrize("outcome,recorded", [("PASS", "pass"), ("FAIL", "fail")])
def test_recheck_flags_without_changing_results(outcome, recorded, slow):
    team = slow.team
    row, result, apply, complete = slow.recheck(
        outcome, {"zone": "cli", "stage2_tests_s": 960.0, "files": ["bin/example"]})
    expected = [{"name": "tests cli (bin)", "result": recorded, "seconds": 800.0, "queued": 200, "group": "integration"},
                {"name": "unit tests (tests/unit)", "result": "pass", "seconds": 360.0, "group": "integration"}]
    assert result["tests"] == expected and result["slow_tests"] == slow.flag()
    assert json.loads((team.dir / "integration-results.jsonl").read_text()) == result
    apply.assert_called_once()
    assert apply.call_args.args[0] is team
    assert apply.call_args.args[1]["M"] == row["M"]
    assert callable(apply.call_args.args[2])
    assert apply.call_args.args[3:] == (expected, "NOW")
    complete.assert_called_once_with(team, row, "NOW")
    assert team.notify.call_args_list == [call("Coord-cli", "REQUEST", slow.request(stage=5)),
        call("Orchestrator", "NOTE", slow.note(("w1", "M", "abcdefghij"), "Stage 5", "slow#1", "opened", "zone cli"))]


@pytest.mark.parametrize("recheck,designer,recipient", [(True, True, "Designer"), (False, False, "Orchestrator")])
def test_bookkeeping_closes_followup(recheck, designer, recipient, slow):
    cl, team = slow.cl, slow.team
    if not designer:
        team.m["assistants"] = []
    path = team.dir / "slow-tests.json"
    path.write_text(json.dumps([{"id": "slow#1", "zone": "cli", "state": "open", "closed": None, "closed_by": None}]))
    with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"):
        cl.member_bookkeeping(team, {"wo": "w1", "slow_fixes": ["slow#1"]}, {"recheck": recheck})
    assert json.loads(path.read_text()) == [
        {"id": "slow#1", "zone": "cli", "state": "closed", "closed": "NOW", "closed_by": "w1"}]
    team.notify.assert_called_once_with(recipient, "NOTE", slow.notice("slow#1", "w1", "review", "Bob"))


def test_set_sharing_a_slow_id_closes_it_once(slow):
    cl, team = slow.cl, slow.team
    path = team.dir / "slow-tests.json"
    path.write_text(json.dumps([{"id": "slow#1", "zone": "cli", "state": "open", "closed": None, "closed_by": None}]))
    with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"):
        for wo in ("w1", "w2"):
            cl.member_bookkeeping(team, {"wo": wo, "slow_fixes": ["slow#1"]}, {"recheck": True})
    assert json.loads(path.read_text()) == [
        {"id": "slow#1", "zone": "cli", "state": "closed", "closed": "NOW", "closed_by": "w1"}]
    team.notify.assert_called_once_with("Designer", "NOTE", slow.notice("slow#1", "w1", "review", "Bob"))


def test_slow_fix_does_not_close_stage7_finding(slow):
    cl, team = slow.cl, slow.team
    directory = team.dir / "findings"
    directory.mkdir()
    (directory / "w1.json").write_text(json.dumps([{"id": "w1#1", "state": "open", "test": "test_one", "commits": ["C"]}]))
    (team.dir / "slow-tests.json").write_text(json.dumps([
        {"id": "slow#1", "zone": "cli", "state": "open", "closed": None, "closed_by": None}]))
    record = {"wo": "w2"}
    cl.tag_wo(team, record, None, ["slow#1"])
    with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"):
        cl.member_bookkeeping(team, record, {"recheck": True})
    assert "fixes" not in record and record["slow_fixes"] == ["slow#1"]
    assert cl.unfixed_failures("C", cl.all_findings(team), {"w2": "C"}, lambda a, b: False) == ["w1#1"]
    assert sorted(path.name for path in directory.glob("*.json")) == ["w1.json"]


def test_step_results_extracts_job_and_cached_run_times(slow, tmp_path):
    steps = [
        ("job", "printf '%s\\n' 'zone-tool: queued 12 s, ran 7 s (job abc)' "
                "'zone-test: PASS (exit 0); record /tmp/record.json'"),
        ("cached", "printf '%s\\n' 'zone-test: PASS at 14:23 already recorded for this exact code; not run again'"),
        ("plain", "printf '%s\\n' 'all passed'"),
    ]
    results = {row["name"]: row for row in slow.cl.step_results(tmp_path, steps, os.environ.copy())}
    assert results["job"].get("queued") == 12
    assert results["job"].get("ran") == 7
    assert results["cached"].get("ran") == 0
    assert "queued" not in results["cached"]
    assert "ran" not in results["plain"]


def test_job_build_time_flows_through_stage2_and_is_excluded_from_test_run(slow, tmp_path):
    command = ("printf '%s\\n' 'zone-tool: queued 12 s, ran 7 s (job abc, build 5 s)' "
               "'zone-test: PASS (exit 0); record /tmp/x.json'")
    [result] = slow.cl.step_results(tmp_path, [("tests cli (bin)", command)], os.environ.copy())
    assert result["build"] == 5
    assert result["ran"] == 7
    [row] = slow.cl.stage2_record([result])
    assert row["build"] == 5
    assert slow.cl.step_run_seconds(row) == 2


def test_real_step_results_and_stage2_record_keep_timing_and_records(slow, tmp_path):
    record = tmp_path / ".test-record.json"
    record.write_text('{"result":"PASS"}')
    command = f"printf '%s\\n' 'zone-test: PASS (exit 0); record {record}'"
    [result] = slow.cl.step_results(tmp_path, [("tests cli (bin)", command)], os.environ.copy())
    assert "start" in result and "end" in result
    assert result["start"] <= result["end"]
    assert result["start"] == round(result["start"], 1)
    assert result["end"] == round(result["end"], 1)
    assert result.get("records") == [str(record)]
    [stage2] = slow.cl.stage2_record([result])
    assert stage2.get("start") == result["start"]
    assert stage2.get("end") == result["end"]
    assert stage2.get("records") == [str(record)]


@pytest.mark.parametrize("concurrent", [True, False], ids=["parallel", "serial"])
def test_step_results_stamps_group_when_given(concurrent, slow, tmp_path):
    steps = [("one", "printf 'a\\n'"), ("two", "printf 'b\\n'")]
    stamped = slow.cl.step_results(tmp_path, steps, os.environ.copy(), concurrent=concurrent, group="compile")
    assert [(row["name"], row["group"]) for row in stamped] == [("one", "compile"), ("two", "compile")]
    plain = slow.cl.step_results(tmp_path, steps, os.environ.copy(), concurrent=concurrent)
    assert [("group" in row) for row in plain] == [False, False]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
