"""Case and answer files (DESIGN.md "cases/cases.json", "answers/answers.json", "Library contract").

load_cases and load_answers each check one file; load_pair loads both and checks them against each other.
Every schema violation raises CaseFileError. A case-level error starts with the case id (or the list index when the
entry has no usable id) and names the field; a file-level error (unreadable file, top level, schema, a missing
top-level key) starts with the file path.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

KINDS = ("comment-doc", "logic-contract", "clean")
RULES_ERAS = ("pre-6011e06", "post-6011e06")
VERDICTS = ("PASS", "FAIL")
SCHEMA = 1

# Full lowercase 40-hex object name. Short or uppercase forms are refused: the leak check compares strings.
_SHA = re.compile(r"[0-9a-f]{40}")

# Case fields in DESIGN.md order, with the Python type each must have. All are required.
_CASE_FIELDS: dict[str, type] = {
    "id": str,
    "kind": str,
    "agent_id": str,
    "transcript": str,
    "review_start": str,
    "lane": str,
    "zone": str,
    "request": str,
    "source_repo": str,
    "base": str,
    "head": str,
    "head_reachable": bool,
    "worktree": str,
    "order_path": str,
    "order_snapshot": str,
    "order_edited_after_review": bool,
    "rules_era": str,
    "brief": str,
}


class CaseFileError(ValueError):
    """A case or answer file breaks the DESIGN.md schema. The message names the case id and the field."""


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    agent_id: str
    transcript: str
    review_start: str
    lane: str
    zone: str
    request: str
    source_repo: str
    base: str
    head: str
    head_reachable: bool
    worktree: str
    order_path: str
    order_snapshot: str
    order_edited_after_review: bool
    rules_era: str
    brief: str


@dataclass(frozen=True)
class Defect:
    file: str
    lines: str
    what: str
    fix_commit: str


@dataclass(frozen=True)
class Answer:
    expected_verdict: str
    defects: list[Defect] = field(default_factory=list)
    later_commits: list[str] = field(default_factory=list)
    relabel_note: str = ""
    evidence: str = ""

    def forbidden_shas(self) -> list[str]:
        """Every SHA a run must not reach: later_commits, then each defect's fix_commit, without repeats."""
        out: list[str] = []
        for sha in [*self.later_commits, *(d.fix_commit for d in self.defects)]:
            if sha not in out:
                out.append(sha)
        return out


def _err(cid: str, fld: str, what: str) -> CaseFileError:
    return CaseFileError(f"{cid}: field {fld!r}: {what}")


def _read_json(path: Path) -> object:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise CaseFileError(f"{path}: cannot read: {e}") from e


def _check_sha(cid: str, fld: str, value: object) -> str:
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise _err(cid, fld, f"not a full 40-hex sha: {value!r}")
    return value


def _check_top(doc: object, path: Path, key: str, kind: type) -> object:
    if not isinstance(doc, dict):
        raise CaseFileError(f"{path}: top level is not an object")
    if doc.get("schema") != SCHEMA:
        raise CaseFileError(f"{path}: schema is {doc.get('schema')!r}, expected {SCHEMA}")
    body = doc.get(key)
    if not isinstance(body, kind):
        raise CaseFileError(f"{path}: {key!r} missing or not a {kind.__name__}")
    return body


def load_cases(path) -> list[Case]:
    """Load and check cases.json. Ids must be unique; SHAs full 40-hex; kind and rules_era from their sets."""
    doc = _read_json(Path(path))
    entries = _check_top(doc, Path(path), "cases", list)
    if isinstance(doc, dict) and not isinstance(doc.get("generated_at"), str):
        raise CaseFileError(f"{path}: 'generated_at' missing or not a string")
    cases: list[Case] = []
    seen: set[str] = set()
    for i, raw in enumerate(entries):
        if not isinstance(raw, dict):
            raise CaseFileError(f"case #{i}: entry is not an object")
        cid = raw.get("id") if isinstance(raw.get("id"), str) and raw.get("id") else f"case #{i}"
        for fld, typ in _CASE_FIELDS.items():
            if fld not in raw:
                raise _err(cid, fld, "missing")
            if not isinstance(raw[fld], typ):
                raise _err(cid, fld, f"expected {typ.__name__}, got {type(raw[fld]).__name__}")
            if typ is str and not raw[fld]:
                raise _err(cid, fld, "empty")
        extra = set(raw) - set(_CASE_FIELDS)
        if extra:
            raise _err(cid, sorted(extra)[0], "not in the schema")
        if raw["kind"] not in KINDS:
            raise _err(cid, "kind", f"{raw['kind']!r} not one of {KINDS}")
        if raw["rules_era"] not in RULES_ERAS:
            raise _err(cid, "rules_era", f"{raw['rules_era']!r} not one of {RULES_ERAS}")
        _check_sha(cid, "base", raw["base"])
        _check_sha(cid, "head", raw["head"])
        if cid in seen:
            raise _err(cid, "id", "duplicate")
        seen.add(cid)
        cases.append(Case(**{k: raw[k] for k in _CASE_FIELDS}))
    return cases


def load_answers(path) -> dict[str, Answer]:
    """Load and check answers.json: verdict PASS or FAIL, defects with full fix_commit SHAs, later_commits SHAs."""
    answers = _check_top(_read_json(Path(path)), Path(path), "answers", dict)
    out: dict[str, Answer] = {}
    for cid, raw in answers.items():
        if not isinstance(raw, dict):
            raise CaseFileError(f"{cid}: answer is not an object")
        for fld, typ in (("expected_verdict", str), ("defects", list), ("later_commits", list),
                         ("relabel_note", str), ("evidence", str)):
            if fld not in raw:
                raise _err(cid, fld, "missing")
            if not isinstance(raw[fld], typ):
                raise _err(cid, fld, f"expected {typ.__name__}, got {type(raw[fld]).__name__}")
        if raw["expected_verdict"] not in VERDICTS:
            raise _err(cid, "expected_verdict", f"{raw['expected_verdict']!r} not one of {VERDICTS}")
        defects: list[Defect] = []
        for j, d in enumerate(raw["defects"]):
            where = f"defects[{j}]"
            if not isinstance(d, dict):
                raise _err(cid, where, "not an object")
            for fld in ("file", "lines", "what", "fix_commit"):
                if not isinstance(d.get(fld), str):
                    raise _err(cid, f"{where}.{fld}", "missing or not a string")
            _check_sha(cid, f"{where}.fix_commit", d["fix_commit"])
            defects.append(Defect(d["file"], d["lines"], d["what"], d["fix_commit"]))
        for j, sha in enumerate(raw["later_commits"]):
            _check_sha(cid, f"later_commits[{j}]", sha)
        out[cid] = Answer(raw["expected_verdict"], defects, list(raw["later_commits"]),
                          raw["relabel_note"], raw["evidence"])
    return out


def load_pair(cases_path, answers_path) -> tuple[list[Case], dict[str, Answer]]:
    """Load both files and check them against each other.

    Every case has exactly one answer and every answer a case; a clean case expects PASS with no defects; any
    other kind expects FAIL with at least one defect.
    """
    cases = load_cases(cases_path)
    answers = load_answers(answers_path)
    ids = {c.id for c in cases}
    for c in cases:
        if c.id not in answers:
            raise _err(c.id, "answers", "case has no answer")
    for cid in answers:
        if cid not in ids:
            raise _err(cid, "answers", "answer has no case")
    for c in cases:
        a = answers[c.id]
        if c.kind == "clean":
            if a.expected_verdict != "PASS" or a.defects:
                raise _err(c.id, "expected_verdict", "a clean case expects PASS with no defects")
        elif a.expected_verdict != "FAIL" or not a.defects:
            raise _err(c.id, "expected_verdict", f"a {c.kind} case expects FAIL with at least one defect")
    return cases, answers
