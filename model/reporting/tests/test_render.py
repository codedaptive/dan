"""render.render_report and pricing.load_pricing."""
import pytest

from conftest import FP_A, FP_B, MODEL_A, MODEL_B, price_row, run_id
from replay_report.pricing import load_pricing
from replay_report.render import render_report
from replay_report.runs import load_runs
from replay_report.score import CANDIDATE_RULE, SCORER_RULE, VERDICT_SOURCE_RULE, aggregate, score_run
from replay_report.scorer import OutsideFinding, ScorerDefect, ScorerScore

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


def _section(md: str, title: str) -> str:
    """The text of the `## <title>` section, up to the next `## ` heading."""
    i = md.index(f"## {title}\n")
    j = md.find("\n## ", i + 1)
    return md[i:j if j >= 0 else len(md)]


def test_candidates_and_unproposed_blocking_listed(built, runs_dir):
    md = _render(built, runs_dir)
    sec = _section(md, "Candidate matches (file + line; proposed, never counted)")
    assert "defect 1 <- ### F1 — stale cache key" in sec
    i = sec.index("blocking findings proposed for no defect")
    assert "F2 — allocation in the hot loop" in sec[i:]
    # F1 is proposed for the defect, so it is not among the findings proposed for no defect.
    assert "F1 — stale cache key" not in sec[i:]


def test_without_scorer_every_run_not_yet_scored(built, runs_dir):
    md = _render(built, runs_dir)
    assert "- scorer: none given; scored 0 of 3; not yet scored 3 (left out of defects-found means)" in md
    assert all(rid in _section(md, "Not yet scored (3)") for rid in (A1, A2, B1))
    # The candidate for A1's defect does not become a defect found.
    assert not any(A1 in l and "1/1" in l for l in md.splitlines() if l.startswith("|"))


def test_numbers_two_decimals(built, runs_dir):
    md = _render(built, runs_dir)
    # Setup A: verdict right [1 (A1 FAIL on FAIL), 1 (A2 PASS on PASS)] and false FAIL [0, 0]; B1 PASS on a FAIL
    # case. Setup A x cr-01's verdict right mean prints as 1.00.
    assert "1.00" in md


# ---------------------------------------------------------------- with the blind scorer's reading

SCORES = "/x/scorer"


@pytest.fixture
def built_scored(make_run, runs_dir, write_answers):
    """A1: scorer agrees (FAIL), finds nothing (though F1 is a file + line candidate) and lists an outside finding.
    B1: ours PASS, scorer FAIL, found the defect. A2: not yet scored."""
    make_run(A1, case="cr-01", final_text=FAIL_TEXT)
    make_run(A2, case="cr-02", final_text="**VERDICT: PASS**")
    make_run(B1, case="cr-01", final_text="**VERDICT: PASS**", model=MODEL_B, fingerprint=FP_B, effort_label="max")
    answers_path = write_answers(ANSWERS)
    rs = load_runs(runs_dir)
    readings = {
        A1: ScorerScore("R0001", "FAIL", [ScorerDefect(1, False, "")],
                        [OutsideFinding("allocation in the hot loop", "zone/src/util.rs")], "a note"),
        B1: ScorerScore("R0002", "FAIL", [ScorerDefect(1, True, "the key ignores the locale")]),
        A2: "no score file scores/R0003.json",
    }
    scores = [score_run(r, ANSWERS[r.case], readings[r.run_id]) for r in rs.normal]
    return rs, scores, aggregate(scores), answers_path


def _render_scored(built_scored, runs_dir):
    rs, scores, stats, answers_path = built_scored
    return render_report(rs, scores, stats, command=CMD, runs_dir=str(runs_dir), answers_path=str(answers_path),
                         pricing=None, pricing_path=None, generated_at=GEN, scores_dir=SCORES)


def test_header_scorer_counts(built_scored, runs_dir):
    md = _render_scored(built_scored, runs_dir)
    header = md[:md.index("|")]
    assert f"- scorer: {SCORES}; scored 2 of 3; not yet scored 1 (left out of defects-found means)" in header


def test_verdict_source_lists_disagreement(built_scored, runs_dir):
    md = _render_scored(built_scored, runs_dir)
    sec = _section(md, "Verdict source")
    assert VERDICT_SOURCE_RULE in sec
    assert "agree on 1 of 2 scored runs" in sec
    assert f"- {B1} (cr-01): ours PASS, scorer FAIL" in sec
    assert A1 not in sec


def test_per_run_and_setup_columns(built_scored, runs_dir):
    md = _render_scored(built_scored, runs_dir)
    rows = {l.split(" | ")[0][2:]: l for l in _section(md, "Per run").splitlines() if l.startswith("| rr-")}
    # run, case, setup, our verdict, scorer verdict, agree, expected, right, false FAIL, defects found, candidates
    a1 = [c.strip() for c in rows[A1].strip("|").split("|")]
    assert a1[3:11] == ["FAIL", "FAIL", "yes", "FAIL", "yes", "no", "0/1", "1"]
    b1 = [c.strip() for c in rows[B1].strip("|").split("|")]
    assert b1[3:11] == ["PASS", "FAIL", "no", "FAIL", "no", "no", "1/1", "0"]
    a2 = [c.strip() for c in rows[A2].strip("|").split("|")]
    assert a2[4:6] == ["—", "—"] and a2[9] == "not yet scored"
    setup = _section(md, "Per setup")
    # Setup A: 1 of 2 runs scored (A1, found 0); its defects-found mean is over that run alone.
    a = next(l for l in setup.splitlines() if l.startswith(f"| {MODEL_A}"))
    cells = [c.strip() for c in a.strip("|").split("|")]
    assert cells[1:4] == ["2", "1/2", "0.00"]
    assert cells[12] == "0/1"


def test_outside_answer_and_scorer_defects_rendered(built_scored, runs_dir):
    md = _render_scored(built_scored, runs_dir)
    sec = _section(md, "Blocking findings outside the answer (scorer)")
    assert f"### {A1} (cr-01)" in sec
    assert "- allocation in the hot loop (zone/src/util.rs)" in sec
    found = _section(md, "Defects found (scorer)")
    assert "- defect 1: found: the key ignores the locale" in found
    assert "- defect 1: not found" in found
    assert "- notes: a note" in found
    assert f"- {A2}: no score file scores/R0003.json" in _section(md, "Not yet scored (1)")


def test_rules_print_scorer_and_candidate_rules(built_scored, runs_dir):
    md = _render_scored(built_scored, runs_dir)
    rules = _section(md, "Rules")
    assert f"Defects found: {SCORER_RULE}" in rules
    assert f"Candidates (never counted): {CANDIDATE_RULE}" in rules
    assert "Matching:" not in md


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
