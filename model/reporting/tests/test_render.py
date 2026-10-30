"""render.render_report and pricing.load_pricing."""
import pytest

from conftest import FP_A, FP_B, MODEL_A, MODEL_B, price_row, run_id
from replay_report.pricing import load_pricing
from replay_report.render import render_report
from replay_report.runs import load_runs
from replay_report.score import aggregate, score_run

CMD = "python3 model/reporting/report.py --runs /x/runs --out /x/out --round r1"
GEN = "2026-10-30T12:00:00Z"

A1 = run_id("cr-01", "20261030T071407Z", "32d367")
A2 = run_id("cr-02", "20261030T091500Z", "a1b2c3")
B1 = run_id("cr-01", "20261030T081000Z", "b0b0b0")
E1 = run_id("cr-01", "20261030T050000Z", "eeeeee")   # excluded, earlier than every normal run
E2 = run_id("cr-02", "20261030T100000Z", "ffffff")   # excluded, later than every normal run
RUNNING = run_id("cr-02", "20261030T110000Z", "cccccc")
START, END = "2026-10-30T07:14:07Z", "2026-10-30T09:15:00Z"
FOOTER = f"command: {CMD} · data: {START} – {END}"

ANSWERS = {
    "cr-01": {"expected_verdict": "FAIL", "defects": [
        {"file": "zone/src/cache.rs", "lines": "621-630", "what": "stale key", "fix_commit": "b743202c0e"}]},
    "cr-02": {"expected_verdict": "PASS", "defects": []},
}

FAIL_TEXT = """**VERDICT: FAIL**

### F1 — stale cache key
**Severity:** high

`cache.rs:625` ignores the locale.

### F2 — allocation in the hot loop
**Severity:** high

`zone/src/util.rs:9` allocates on every call.
"""


@pytest.fixture
def built(make_run, runs_dir, write_answers):
    make_run(A1, case="cr-01", final_text=FAIL_TEXT)
    make_run(A2, case="cr-02", final_text="**VERDICT: PASS**")
    make_run(B1, case="cr-01", final_text="**VERDICT: PASS**", model=MODEL_B, fingerprint=FP_B, effort_label="max")
    make_run(E1, case="cr-01", final_text="partial", status="error", returncode=1)
    make_run(E2, case="cr-02", final_text=None)
    make_run(RUNNING, case="cr-02", final_text=None, result_json=False)
    answers_path = write_answers(ANSWERS)
    rs = load_runs(runs_dir)
    scores = [score_run(r, ANSWERS[r.case]) for r in rs.normal]
    return rs, scores, aggregate(scores), answers_path


def _render(built, runs_dir, pricing=None, pricing_path=None):
    rs, scores, stats, answers_path = built
    return render_report(rs, scores, stats, command=CMD, runs_dir=str(runs_dir), answers_path=str(answers_path),
                         pricing=pricing, pricing_path=pricing_path, generated_at=GEN)


def test_header_has_command_inputs_time_range_and_generated(built, runs_dir):
    md = _render(built, runs_dir)
    header = md[:md.index("|")]
    assert CMD in header
    assert str(runs_dir) in header
    assert str(built[3]) in header
    assert "pending replay-pricing" in header
    assert START in header and END in header
    assert GEN in header


def test_time_range_ignores_excluded_runs(built, runs_dir):
    md = _render(built, runs_dir)
    assert "2026-10-30T05:00:00Z" not in md
    assert "2026-10-30T10:00:00Z" not in md


def test_every_table_followed_by_command_and_range(built, runs_dir):
    md = _render(built, runs_dir)
    # Setup, setup x case and per-run tables at least.
    assert md.count(FOOTER) >= 3
    lines = md.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("|") and (i + 1 == len(lines) or not lines[i + 1].startswith("|")):
            following = [l for l in lines[i + 1:] if l.strip()]
            assert following and following[0] == FOOTER, f"table ending at line {i} not followed by the footer"


def test_without_pricing_cost_pending(built, runs_dir):
    md = _render(built, runs_dir)
    assert "pending replay-pricing" in md
    assert "1.81" not in md


def test_with_pricing_cost_shown_and_missing_run_pending(built, runs_dir, write_pricing):
    p = write_pricing([price_row(A1, 1.81), price_row(B1, 0.5, complete=False)], running=[RUNNING])
    pricing = load_pricing(p)
    md = _render(built, runs_dir, pricing=pricing, pricing_path=str(p))
    assert str(p) in md[:md.index("|")]
    assert any(A1 in l and "1.81" in l for l in md.splitlines())
    assert any(A2 in l and "pending replay-pricing" in l for l in md.splitlines())
    assert "(incomplete)" in md


def test_setup_n_below_two_marked(built, runs_dir):
    md = _render(built, runs_dir)
    assert "n < 2: not compared" in md
    assert f"{MODEL_B} / max / {FP_B[:8]}" in md
    assert f"{MODEL_A} / high / {FP_A[:8]}" in md


def test_excluded_and_running_listed_with_reasons(built, runs_dir):
    md = _render(built, runs_dir)
    assert any(E1 in l and "error (returncode 1)" in l for l in md.splitlines())
    assert any(E2 in l and "no result event" in l for l in md.splitlines())
    assert RUNNING in md


def test_unmatched_blocking_listed_for_blind_read(built, runs_dir):
    md = _render(built, runs_dir)
    i = md.index("for Designer-Model's blind read")
    assert "F2 — allocation in the hot loop" in md[i:]
    # F1 matched the defect, so it is not an unmatched finding.
    assert "F1 — stale cache key" not in md[i:]


def test_numbers_two_decimals(built, runs_dir):
    md = _render(built, runs_dir)
    # Setup A: defects found [1, 0] -> mean 0.50.
    assert "0.50" in md


# ---------------------------------------------------------------- pricing

def test_load_pricing_rows(write_pricing):
    p = write_pricing([price_row(A1, 1.81, num_turns=9, model_time_s=40.25, tool_time_s=12.5),
                       price_row(B1, None, complete=False)])
    rows = load_pricing(p)
    assert set(rows) == {A1, B1}
    a = rows[A1]
    assert (a.cost_usd, a.cost_complete, a.num_turns, a.model_time_s, a.tool_time_s) == (1.81, True, 9, 40.25, 12.5)
    assert rows[B1].cost_usd is None
    assert rows[B1].cost_complete is False
