"""score_run and aggregate."""
import dataclasses

import pytest

from conftest import FP_A, FP_B, MODEL_A, MODEL_B
from replay_report.score import aggregate, score_run
from replay_report.scorer import NO_SCORES, OutsideFinding, ScorerDefect, ScorerScore

FAIL_ANSWER = {"expected_verdict": "FAIL", "defects": [
    {"file": "zone/src/cache.rs", "lines": "621-630", "what": "stale key", "fix_commit": "b743202c0e"},
    {"file": "zone/src/load.rs", "lines": "107,134,166", "what": "no guard", "fix_commit": "b743202c0e"},
]}
PASS_ANSWER = {"expected_verdict": "PASS", "defects": []}

FAIL_ONE_HIT = """**VERDICT: FAIL**

### F1 — stale cache key
**Severity: CRITICAL, blocking. Confidence: high.**

The key at `src/cache.rs:625–627` ignores the locale.

### F2 — unrelated worry
**Severity:** high

`zone/src/util.rs:9` allocates per call.

### F3 — wording
**Severity:** low

`zone/src/load.rs:107` comment could be clearer.
"""


def test_score_run_fields(run_from_text):
    run = run_from_text(FAIL_ONE_HIT)
    s = score_run(run, FAIL_ANSWER)
    assert s.run is run
    assert s.verdict == "FAIL"
    assert s.expected == "FAIL"
    assert s.verdict_right is True
    assert s.false_fail is False
    assert s.defects_total == 2
    # No scorer reading: defects found is unknown, never taken from the candidates.
    assert s.defects_found is None
    assert s.not_scored == NO_SCORES
    assert s.scored is False
    assert s.verdicts_agree is None
    assert s.candidates == [(1, "### F1 — stale cache key")]
    assert [f.title for f in s.unmatched_blocking] == ["### F2 — unrelated worry"]
    assert [f.title for f in s.findings] == ["### F1 — stale cache key", "### F2 — unrelated worry", "### F3 — wording"]


def test_false_fail(run_from_text):
    s = score_run(run_from_text("**VERDICT: FAIL**\n\n1. The cache key ignores the locale.\n"), PASS_ANSWER)
    assert s.false_fail is True
    assert s.verdict_right is False
    assert s.defects_total == 0


def test_pass_on_pass_case_right(run_from_text):
    s = score_run(run_from_text("**VERDICT: PASS**"), PASS_ANSWER)
    assert s.verdict_right is True
    assert s.false_fail is False


def test_pass_on_fail_case_wrong_not_false_fail(run_from_text):
    s = score_run(run_from_text("**VERDICT: PASS**"), FAIL_ANSWER)
    assert s.verdict_right is False
    assert s.false_fail is False


@pytest.mark.parametrize("answer", [PASS_ANSWER, FAIL_ANSWER])
def test_unknown_never_right(run_from_text, answer):
    s = score_run(run_from_text("## Review\n\n**Verdict: not determined.** neither PASS nor FAIL is justified"), answer)
    assert s.verdict == "UNKNOWN"
    assert s.verdict_right is False
    assert s.false_fail is False


# ---------------------------------------------------------------- aggregate

def _scores(run_from_text, found, *, model=MODEL_A, fp=FP_A, effort="high", text="**VERDICT: FAIL**"):
    base = score_run(run_from_text(text, model=model, fingerprint=fp, effort_label=effort), FAIL_ANSWER)
    return [dataclasses.replace(base, defects_found=n, not_scored=None) for n in found]


def test_aggregate_spread_vector(run_from_text):
    stats = aggregate(_scores(run_from_text, [2, 0, 1]))
    assert len(stats) == 1
    st = stats[0]
    assert st.fingerprint == FP_A
    assert st.label == f"{MODEL_A} / high / {FP_A[:8]}"
    assert st.n == 3
    assert len(st.runs) == 3
    d = st.defects_found
    assert (d.n, d.mean, d.stdev, d.min, d.max) == (3, 1.0, 1.0, 0, 2)
    assert st.defects_found_sum == 3
    assert st.defects_total_sum == 6


def test_aggregate_booleans_count_zero_one(run_from_text):
    right = score_run(run_from_text("**VERDICT: FAIL**"), FAIL_ANSWER)
    false_fail = score_run(run_from_text("**VERDICT: FAIL**"), PASS_ANSWER)
    st = aggregate([right, false_fail])[0]
    assert st.verdict_right.mean == 0.5
    assert (st.verdict_right.min, st.verdict_right.max) == (0, 1)
    assert st.false_fail.mean == 0.5
    assert st.false_fail.n == 2


def test_aggregate_single_run_stdev_none(run_from_text):
    st = aggregate(_scores(run_from_text, [1]))[0]
    assert st.n == 1
    assert st.defects_found.stdev is None
    assert st.false_fail.stdev is None
    assert st.verdict_right.stdev is None
    assert st.defects_found.mean == 1.0


def test_aggregate_groups_by_fingerprint_sorted_by_label(run_from_text):
    b = _scores(run_from_text, [1], model=MODEL_B, fp=FP_B, effort="max")
    a = _scores(run_from_text, [0, 2], model=MODEL_A, fp=FP_A)
    stats = aggregate(b + a)
    assert [s.fingerprint for s in stats] == [FP_A, FP_B]
    assert [s.n for s in stats] == [2, 1]
    assert stats[1].label == f"{MODEL_B} / max / {FP_B[:8]}"


# ---------------------------------------------------------------- defects found come from the scorer only

ONE_DEFECT = {"expected_verdict": "FAIL", "defects": [
    {"file": "zone/src/cache.rs", "lines": "621-630", "what": "stale key", "fix_commit": "b743202c0e"}]}
# Cites the defect's file within 5 lines of it, but names a different problem: file + line proposes it.
CITES_FILE_LINE = ("**VERDICT: FAIL**\n\n### F1 — wrong log level\n**Severity:** high\n\n"
                   "`zone/src/cache.rs:633` logs at debug.\n")
# Describes the defect's problem with no file:line cite: no candidate.
NO_CITE = "**VERDICT: FAIL**\n\n### F1 — the cache key ignores the locale\n**Severity:** high\n\nStale entries.\n"


def _score(found: list[bool], verdict: str = "FAIL", outside=()) -> ScorerScore:
    return ScorerScore(blind_id="Rabc", verdict=verdict,
                       defects=[ScorerDefect(n=n, found=f, where="w" if f else "") for n, f in enumerate(found, 1)],
                       blocking_outside_answer=list(outside), notes="n1")


def test_orc607_file_line_cite_scorer_not_found_counts_zero(run_from_text):
    s = score_run(run_from_text(CITES_FILE_LINE), ONE_DEFECT, _score([False]))
    assert s.defects_found == 0
    assert s.candidates == [(1, "### F1 — wrong log level")]
    assert s.scored is True


def test_orc607_scorer_found_without_cite_counts_one(run_from_text):
    s = score_run(run_from_text(NO_CITE), ONE_DEFECT, _score([True]))
    assert s.defects_found == 1
    assert s.candidates == []


def test_scorer_fields_carried(run_from_text):
    out = (OutsideFinding(finding="unbounded retry", file="zone/src/net.rs"),)
    s = score_run(run_from_text("**VERDICT: PASS**"), ONE_DEFECT, _score([True], verdict="FAIL", outside=out))
    assert s.verdict == "PASS"
    assert s.scorer_verdict == "FAIL"
    assert s.verdicts_agree is False
    # Verdict right comes from our verdict (VERDICT_SOURCE_RULE), not the scorer's FAIL.
    assert s.verdict_right is False
    assert s.scorer_found == {1: True}
    assert s.scorer_where == {1: "w"}
    assert s.blocking_outside_answer == list(out)
    assert s.scorer_notes == "n1"
    assert s.blind_id == "Rabc"


def test_not_scored_reason_carried(run_from_text):
    s = score_run(run_from_text(CITES_FILE_LINE), ONE_DEFECT, "no blind-key row for the run")
    assert s.not_scored == "no blind-key row for the run"
    assert s.defects_found is None
    assert s.scorer_verdict is None


def test_aggregate_defects_found_over_scored_runs_only(run_from_text):
    a = score_run(run_from_text("**VERDICT: FAIL**"), ONE_DEFECT, _score([True]))
    b = score_run(run_from_text("**VERDICT: PASS**"), ONE_DEFECT, _score([False]))
    c = score_run(run_from_text(CITES_FILE_LINE), ONE_DEFECT, "no score file")
    st = aggregate([a, b, c])[0]
    assert st.n == 3
    assert st.scored == 2
    assert (st.defects_found.n, st.defects_found.mean) == (2, 0.5)
    assert (st.defects_found_sum, st.defects_total_sum) == (1, 2)
    # Verdict right over all 3 runs: a and c (FAIL on a FAIL case) are right, b is not.
    assert st.verdict_right.n == 3
    assert st.verdict_right.mean == pytest.approx(2 / 3)


def test_readme_rule_texts_word_for_word():
    from pathlib import Path

    from replay_report import score
    readme = (Path(score.__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    for name in ("VERDICT_SOURCE_RULE", "SCORER_RULE", "FINDINGS_RULE", "BLOCKING_RULE", "CANDIDATE_RULE"):
        assert getattr(score, name) in readme, f"README.md's copy of {name} differs from the constant"
    assert "## Matching rule" not in readme


def test_verdict_source_rule_scopes_its_n_claim():
    # Defects-found columns use scored runs only, so the rule must not claim every column shares one n.
    from replay_report.score import VERDICT_SOURCE_RULE
    assert "every column has the same n" not in VERDICT_SOURCE_RULE
    assert "computed over every answered run, scored or not" in VERDICT_SOURCE_RULE
    assert "defects-found columns use scored runs only" in VERDICT_SOURCE_RULE


def test_aggregate_no_scored_run_has_no_defects_spread(run_from_text):
    st = aggregate([score_run(run_from_text("**VERDICT: FAIL**"), ONE_DEFECT)])[0]
    assert st.scored == 0
    assert st.defects_found is None
    assert (st.defects_found_sum, st.defects_total_sum) == (0, 0)
