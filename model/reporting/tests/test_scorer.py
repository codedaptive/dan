"""replay_report.scorer: reading Designer-Model's blind scorer output and joining it to our runs.

Every scorer out dir here is built under tmp_path by the write_scores fixture, never Designer-Model's folders.
"""
import json

import pytest

from conftest import run_id, scorer_json, wrapper
from replay_report.runs import load_runs
from replay_report.scorer import (NO_KEY_ROW, ScoreError, fit_reason, join_scores, parse_score, read_blind_key)

ANSWER = {"expected_verdict": "FAIL", "defects": [
    {"file": "zone/src/cache.rs", "lines": "621-630", "what": "stale key", "fix_commit": "b743202c0e"},
    {"file": "zone/src/load.rs", "lines": "107", "what": "no guard", "fix_commit": "b743202c0e"}]}
GOOD = scorer_json([True, False], outside=(("unbounded retry", "zone/src/net.rs"),), notes="ok")


# ---------------------------------------------------------------- parsing one score file

@pytest.mark.parametrize("text", [
    wrapper(GOOD, fence="```json"),
    wrapper(GOOD, fence="```"),
    wrapper(GOOD, fence=None),
    json.dumps(GOOD),
], ids=["fenced-json", "fenced-plain", "unfenced", "bare-scorer-json"])
def test_parse_accepts(text):
    s = parse_score(text, "R1")
    assert s.blind_id == "R1"
    assert s.verdict == "FAIL"
    assert [(d.n, d.found, d.where) for d in s.defects] == [(1, True, "words for defect 1"), (2, False, "")]
    assert s.defects_found == 1
    assert [(o.finding, o.file) for o in s.blocking_outside_answer] == [("unbounded retry", "zone/src/net.rs")]
    assert s.notes == "ok"


def test_parse_none_verdict_is_unknown_and_case_insensitive():
    assert parse_score(json.dumps(scorer_json([], verdict="none")), "R").verdict == "UNKNOWN"
    assert parse_score(json.dumps(scorer_json([], verdict="pass")), "R").verdict == "PASS"


def test_parse_optional_fields_absent():
    s = parse_score(json.dumps({"verdict": "PASS", "defects": [{"n": 1, "found": False}]}), "R")
    assert s.defects[0].where == ""
    assert s.blocking_outside_answer == []
    assert s.notes == ""


def _with(**changes):
    d = scorer_json([True])
    d.update(changes)
    return wrapper(d)


@pytest.mark.parametrize("text, why", [
    (json.dumps({"type": "result", "is_error": True, "result": json.dumps(scorer_json([True]))}), "is_error"),
    (json.dumps({"type": "result", "is_error": False, "result": "I could not score this."}), "not JSON"),
    (_with(verdict="MAYBE"), "verdict"),
    (_with(defects=[{"n": True, "found": True}]), "n is not an integer"),
    (_with(defects={"n": 1, "found": True}), "defects is not a list"),
    (_with(defects=[{"n": 1, "found": "yes"}]), "found"),
    (_with(defects=[{"n": 1, "found": True, "where": 3}]), "where"),
    (_with(blocking_outside_answer=[{"file": "a.rs"}]), "finding"),
    (_with(notes=["x"]), "notes"),
    ("[1, 2]", "not a JSON object"),
    ("{not json", "not JSON"),
    (json.dumps({"type": "result"}), "neither"),
    (json.dumps({"result": json.dumps([1])}), "not an object"),
], ids=["is_error", "result-not-json", "verdict-maybe", "n-bool", "defects-not-list", "found-not-bool",
        "where-not-str", "outside-no-finding", "notes-not-str", "array", "file-not-json", "no-result",
        "inner-array"])
def test_parse_refuses(text, why):
    with pytest.raises(ScoreError, match=why):
        parse_score(text, "R")


# ---------------------------------------------------------------- blind-key.csv

def test_read_blind_key_missing_file(tmp_path):
    with pytest.raises(OSError):
        read_blind_key(tmp_path)


def test_read_blind_key_missing_column(tmp_path):
    (tmp_path / "blind-key.csv").write_text("blind_id,run\nR1,rr-x\n")
    with pytest.raises(ValueError, match="case"):
        read_blind_key(tmp_path)


def test_read_blind_key_empty_file(tmp_path):
    (tmp_path / "blind-key.csv").write_text("")
    with pytest.raises(ValueError, match="missing column"):
        read_blind_key(tmp_path)


# ---------------------------------------------------------------- join

R_OK = run_id("cr-01", "20261030T071407Z", "000001")


@pytest.fixture
def one_run(make_run, runs_dir):
    make_run(R_OK, case="cr-01", final_text="**VERDICT: FAIL**")
    return next(r for r in load_runs(runs_dir).normal if r.run_id == R_OK)


def _join(d, run, answer=ANSWER):
    return join_scores(d, read_blind_key(d), [(run, answer)])[run.run_id]


def test_join_scored(one_run, write_scores):
    d = write_scores([("R0001", R_OK, "cr-01")], {"R0001": GOOD})
    s = _join(d, one_run)
    assert not isinstance(s, str), s
    assert s.blind_id == "R0001"
    assert s.defects_found == 1


def test_join_ignores_rows_and_files_for_runs_we_do_not_score(one_run, write_scores):
    other = run_id("cr-02", "20261030T081500Z", "000002")
    d = write_scores([("R0001", R_OK, "cr-01"), ("R0002", other, "cr-02"), ("../bad", "rr-elsewhere", "cr-09")],
                     {"R0001": GOOD, "R0002": "not json"})
    out = join_scores(d, read_blind_key(d), [(one_run, ANSWER)])
    assert list(out) == [R_OK]
    assert not isinstance(out[R_OK], str)


def _reason(d, run, answer=ANSWER) -> str:
    r = _join(d, run, answer)
    assert isinstance(r, str), f"expected a not-yet-scored reason, got {r!r}"
    return r


def test_join_reasons_are_distinct(one_run, write_scores, tmp_path):
    reasons = {}

    def fresh(rows, files=None, raw=None):
        import shutil
        shutil.rmtree(tmp_path / "scorer", ignore_errors=True)
        d = write_scores(rows, files)
        if raw:
            (d / "scores" / f"{raw}.raw").write_text("partial")
        return d

    reasons["no key row"] = _reason(fresh([("R0009", "rr-other", "cr-01")], {"R0009": GOOD}), one_run)
    reasons["no file"] = _reason(fresh([("R0001", R_OK, "cr-01")], raw="R0001"), one_run)
    reasons["case"] = _reason(fresh([("R0001", R_OK, "cr-07")], {"R0001": GOOD}), one_run)
    reasons["bad id"] = _reason(fresh([("../x", R_OK, "cr-01")]), one_run)
    reasons["duplicate"] = _reason(fresh([("R0001", R_OK, "cr-01"), ("R0002", R_OK, "cr-01")],
                                         {"R0001": GOOD, "R0002": GOOD}), one_run)
    reasons["unreadable"] = _reason(fresh([("R0001", R_OK, "cr-01")], {"R0001": _with(verdict="MAYBE")}),
                                    one_run)
    reasons["n out of range"] = _reason(
        fresh([("R0001", R_OK, "cr-01")], {"R0001": scorer_json([True, False, True])}), one_run)
    reasons["n missing"] = _reason(fresh([("R0001", R_OK, "cr-01")], {"R0001": scorer_json([True])}), one_run)
    dup_n = scorer_json([True, False])
    dup_n["defects"][1]["n"] = 1
    reasons["n repeated"] = _reason(fresh([("R0001", R_OK, "cr-01")], {"R0001": dup_n}), one_run)

    assert reasons["no key row"] == NO_KEY_ROW
    assert "no score file" in reasons["no file"] and ".raw" in reasons["no file"]
    assert "case" in reasons["case"] and "cr-07" in reasons["case"]
    assert "not a plain name" in reasons["bad id"]
    assert "2 blind-key rows" in reasons["duplicate"]
    assert reasons["unreadable"].startswith("unreadable score file") and "verdict" in reasons["unreadable"]
    for k in ("n out of range", "n missing", "n repeated"):
        assert reasons[k].startswith("score does not fit the answer"), (k, reasons[k])
    # Each failure has its own text (the fit reasons say which numbers were wrong).
    assert len(set(reasons.values())) == len(reasons)


def test_join_bad_blind_id_builds_no_path(one_run, write_scores, tmp_path):
    # A file at the place "../x.json" would resolve to must not be read.
    d = write_scores([("../x", R_OK, "cr-01")])
    (d / "x.json").write_text(wrapper(scorer_json([True, True])))
    assert "not a plain name" in _reason(d, one_run)


def test_join_pass_case_with_no_defects(one_run, write_scores):
    d = write_scores([("R0001", R_OK, "cr-01")], {"R0001": scorer_json([], verdict="PASS")})
    s = _join(d, one_run, {"expected_verdict": "PASS", "defects": []})
    assert not isinstance(s, str), s
    assert s.defects_found == 0


def test_fit_checks_defect_numbers_only_not_which_answers_file():
    # fit_reason's one check is n == 1..k for the answer in use. A reordered answers file with the same defect
    # count is not detected (the scorer's output does not name the answers file it read): README's documented limit.
    score = parse_score(json.dumps(GOOD), "R0001")
    reordered = dict(ANSWER, defects=list(reversed(ANSWER["defects"])))
    assert fit_reason(score, ANSWER) is None
    assert fit_reason(score, reordered) is None
    assert fit_reason(score, dict(ANSWER, defects=ANSWER["defects"][:1])) is not None
