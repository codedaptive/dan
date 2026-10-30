"""score_run and aggregate."""
import dataclasses

import pytest

from conftest import FP_A, FP_B, MODEL_A, MODEL_B
from replay_report.score import aggregate, score_run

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
    assert s.defects_found == 1
    assert s.matched == [(0, "### F1 — stale cache key")]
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
    return [dataclasses.replace(base, defects_found=n) for n in found]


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
