"""runs.py: loading run folders into normal / excluded / running."""
from datetime import datetime, timezone

from conftest import FP_A, MODEL_A, run_id
from replay_report.runs import load_runs, parse_run_stamp

R1 = run_id("cr-01", "20261030T071407Z", "32d367")
R2 = run_id("cr-02", "20261030T081500Z", "a1b2c3")


def test_parse_run_stamp_gives_aware_utc():
    assert parse_run_stamp(R1) == datetime(2026, 10, 30, 7, 14, 7, tzinfo=timezone.utc)


def test_parse_run_stamp_none_without_stamp():
    assert parse_run_stamp("rr-cr-01-nostamp-32d367") is None


def test_normal_run_fields(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="**VERDICT: PASS**", effort_label="xhigh", num_turns=11)
    rs = load_runs(runs_dir)
    assert [r.run_id for r in rs.normal] == [R1]
    r = rs.normal[0]
    assert r.case == "cr-01"
    assert r.effort_label == "xhigh"
    assert r.fingerprint == FP_A
    assert r.status == "normal"
    assert r.returncode == 0
    assert r.elapsed_s == 61.5
    assert r.final_text == "**VERDICT: PASS**"
    assert r.num_turns == 11
    assert r.started == datetime(2026, 10, 30, 7, 14, 7, tzinfo=timezone.utc)
    assert rs.excluded == [] and rs.running == []


def test_model_comes_from_init_not_model_usage(make_run, runs_dir):
    # modelUsage lists a subagent's model too; the label must still be the init event's model.
    make_run(R1, case="cr-01", final_text="x", subagent_model="claude-haiku-4-5")
    assert load_runs(runs_dir).normal[0].model == MODEL_A


def test_model_question_mark_without_init(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="x", model=None)
    assert load_runs(runs_dir).normal[0].model == "?"


def test_num_turns_none_when_absent(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="x", num_turns=None)
    assert load_runs(runs_dir).normal[0].num_turns is None


def test_normal_sorted_by_run_id(make_run, runs_dir):
    make_run(R2, case="cr-02", final_text="b")
    make_run(R1, case="cr-01", final_text="a")
    assert [r.run_id for r in load_runs(runs_dir).normal] == [R1, R2]


def test_error_status_excluded_with_returncode(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="partial", status="error", returncode=1)
    rs = load_runs(runs_dir)
    assert rs.normal == []
    assert rs.excluded == [(R1, "error (returncode 1)")]


def test_no_result_event_excluded(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text=None)
    rs = load_runs(runs_dir)
    assert rs.normal == []
    assert rs.excluded == [(R1, "no result event")]


def test_folder_without_result_json_is_running(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text=None, result_json=False)
    rs = load_runs(runs_dir)
    assert rs.running == [R1]
    assert rs.normal == [] and rs.excluded == []


def test_non_folders_ignored(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="x")
    (runs_dir / "notes.txt").write_text("not a run")
    rs = load_runs(runs_dir)
    assert [r.run_id for r in rs.normal] == [R1]
    assert rs.excluded == [] and rs.running == []


def test_bad_json_lines_skipped(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="**VERDICT: FAIL**", extra_stream_lines=("{not json", "", "[1, 2"))
    rs = load_runs(runs_dir)
    assert rs.normal[0].final_text == "**VERDICT: FAIL**"
    assert rs.normal[0].model == MODEL_A


def test_load_writes_nothing(make_run, runs_dir):
    make_run(R1, case="cr-01", final_text="x")
    make_run(R2, case="cr-02", final_text=None, result_json=False)
    before = sorted(str(p.relative_to(runs_dir)) for p in runs_dir.rglob("*"))
    load_runs(runs_dir)
    assert sorted(str(p.relative_to(runs_dir)) for p in runs_dir.rglob("*")) == before
