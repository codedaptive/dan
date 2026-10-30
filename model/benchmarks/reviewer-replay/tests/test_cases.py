"""rr.cases: the case and answer files load, and every schema violation names the case id.

load_cases and load_answers check one file each. The checks that need both files (every case has
exactly one answer and the reverse; a clean case is PASS with no defects) run in load_pair, which
loads both and returns (cases, answers).
"""
import copy
import json
from pathlib import Path

import pytest

from rr.cases import CaseFileError, load_answers, load_cases, load_pair

ROOT = Path(__file__).resolve().parent.parent
REAL_CASES = ROOT / "cases" / "cases.json"
REAL_ANSWERS = ROOT / "answers" / "answers.json"
REAL_CASES_MD = ROOT / "cases" / "cases.md"

SHA_A = "a" * 40
SHA_B = "b" * 40
SHA_C = "c" * 40


def _case(cid: str, kind: str) -> dict:
    return {
        "id": cid,
        "kind": kind,
        "agent_id": "a312073d164087656",
        "transcript": f"/tmp/transcripts/agent-{cid}.jsonl",
        "review_start": "2026-10-29T13:17:58Z",
        "lane": "aria-mcp-server",
        "zone": "apps/aria-mcp-server",
        "request": f"req-{cid}",
        "source_repo": "/tmp/src.git",
        "base": SHA_A,
        "head": SHA_B,
        "head_reachable": False,
        "worktree": f"/tmp/wt/agent-{cid}",
        "order_path": f"/tmp/orders/req-{cid}.md",
        "order_snapshot": f"cases/orders/{cid}.md",
        "order_edited_after_review": False,
        "rules_era": "post-6011e06",
        "brief": f"review request req-{cid}",
    }


def _answer(verdict: str, defects: bool) -> dict:
    return {
        "expected_verdict": verdict,
        "defects": [{"file": "docs/X.md", "lines": "1-2", "what": "stale row", "fix_commit": SHA_C}]
        if defects else [],
        "later_commits": [SHA_C],
        "relabel_note": "",
        "evidence": "fix commit after head",
    }


def _valid():
    cases = {"schema": 1, "generated_at": "2026-10-29T22:00:00Z", "cases": [
        _case("cr-01", "comment-doc"),
        _case("cr-02", "logic-contract"),
        _case("cr-03", "clean"),
    ]}
    answers = {"schema": 1, "answers": {
        "cr-01": _answer("FAIL", True),
        "cr-02": _answer("FAIL", True),
        "cr-03": _answer("PASS", False),
    }}
    return cases, answers


def _write(tmp_path: Path, cases: dict, answers: dict):
    cp = tmp_path / "cases.json"
    ap = tmp_path / "answers.json"
    cp.write_text(json.dumps(cases))
    ap.write_text(json.dumps(answers))
    return cp, ap


def test_valid_files_load(tmp_path):
    cp, ap = _write(tmp_path, *_valid())
    cases = load_cases(cp)
    answers = load_answers(ap)
    assert [c.id for c in cases] == ["cr-01", "cr-02", "cr-03"]
    assert cases[1].kind == "logic-contract"
    assert cases[0].head == SHA_B
    assert set(answers) == {"cr-01", "cr-02", "cr-03"}
    assert answers["cr-01"].expected_verdict == "FAIL"
    assert answers["cr-01"].defects[0].fix_commit == SHA_C
    assert answers["cr-03"].defects == []
    pc, pa = load_pair(cp, ap)
    assert [c.id for c in pc] == ["cr-01", "cr-02", "cr-03"]
    assert set(pa) == {"cr-01", "cr-02", "cr-03"}


def _expect_cases_error(tmp_path, cases, cid):
    cp, _ = _write(tmp_path, cases, _valid()[1])
    with pytest.raises(CaseFileError, match=cid):
        load_cases(cp)


def test_missing_field(tmp_path):
    cases, _ = _valid()
    del cases["cases"][1]["zone"]
    _expect_cases_error(tmp_path, cases, "cr-02")


def test_bad_kind(tmp_path):
    cases, _ = _valid()
    cases["cases"][1]["kind"] = "style"
    _expect_cases_error(tmp_path, cases, "cr-02")


def test_short_sha(tmp_path):
    cases, _ = _valid()
    cases["cases"][1]["head"] = SHA_B[:10]
    _expect_cases_error(tmp_path, cases, "cr-02")


def test_duplicate_id(tmp_path):
    cases, _ = _valid()
    cases["cases"].append(copy.deepcopy(cases["cases"][1]))
    _expect_cases_error(tmp_path, cases, "cr-02")


def test_case_without_answer(tmp_path):
    cases, answers = _valid()
    del answers["answers"]["cr-02"]
    cp, ap = _write(tmp_path, cases, answers)
    with pytest.raises(CaseFileError, match="cr-02"):
        load_pair(cp, ap)


def test_answer_without_case(tmp_path):
    cases, answers = _valid()
    answers["answers"]["cr-09"] = _answer("FAIL", True)
    cp, ap = _write(tmp_path, cases, answers)
    with pytest.raises(CaseFileError, match="cr-09"):
        load_pair(cp, ap)


def test_clean_case_with_defects(tmp_path):
    cases, answers = _valid()
    answers["answers"]["cr-03"] = _answer("PASS", True)
    cp, ap = _write(tmp_path, cases, answers)
    with pytest.raises(CaseFileError, match="cr-03"):
        load_pair(cp, ap)


# The real files, as extract.py build wrote them.

def test_real_files_load():
    cases, answers = load_pair(REAL_CASES, REAL_ANSWERS)
    assert 10 <= len(cases) <= 15
    assert {c.kind for c in cases} == {"comment-doc", "logic-contract", "clean"}
    assert set(answers) == {c.id for c in cases}


def test_real_ids_listed_in_cases_md():
    md = REAL_CASES_MD.read_text()
    for c in load_cases(REAL_CASES):
        assert c.id in md, c.id


def test_real_briefs_hold_no_answer_sha():
    cases, answers = load_pair(REAL_CASES, REAL_ANSWERS)
    for c in cases:
        a = answers[c.id]
        forbidden = set(a.later_commits) | {d.fix_commit for d in a.defects}
        for sha in forbidden:
            assert sha not in c.brief, (c.id, sha)
            assert sha[:10] not in c.brief, (c.id, sha[:10])
