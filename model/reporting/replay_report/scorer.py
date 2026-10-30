"""Designer-Model's blind scorer output (`--scores DIR`), read-only.

The scorer's out dir is written by Designer-Model's replay_collect.py and replay_score.sh:

- DIR/blind-key.csv: columns blind_id, run, case. `run` is the run folder's name (replay_collect.py takes
  os.path.basename of the run dir), which is our Run.run_id.
- DIR/scores/<blind id>.json: the `claude -p --output-format json` wrapper. The scorer's JSON is the wrapper's
  `result` string, possibly in a ``` or ```json fence. A file that already is the scorer's JSON (it has `verdict`
  and `defects` and no `result`) is read as it stands. A call that failed leaves only DIR/scores/<blind id>.raw,
  which is not a score file.

The scorer's JSON (replay_score_prompts.py RULES): {"verdict": "PASS"|"FAIL"|"none", "defects": [{"n", "found",
"where"}], "blocking_outside_answer": [{"finding", "file"}], "notes"}; defect `n` is 1-based, in the answer's
order. Each run we score ends up with a ScorerScore or a "not yet scored" reason (a str); runs not yet scored are
left out of defects-found means.
"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .runs import Run

KEY_FILE = "blind-key.csv"
KEY_COLUMNS = ("blind_id", "run", "case")
# A blind id becomes a file name under DIR/scores; only a plain name may, so a key row cannot point the reader at
# a file outside that folder ("../x", "/etc/x").
BLIND_ID_RE = re.compile(r"[A-Za-z0-9_-]+")

NO_SCORES = "no --scores given"
NO_KEY_ROW = "no blind-key row for the run"
# The scorer's verdict word "none" (blocked, undecided or no verdict) is our UNKNOWN.
VERDICTS = {"PASS": "PASS", "FAIL": "FAIL", "NONE": "UNKNOWN"}


class ScoreError(ValueError):
    """A score file that cannot be read as the scorer's JSON; the message is the reason."""


@dataclass(frozen=True)
class ScorerDefect:
    n: int          # 1-based, the answer's defect order
    found: bool
    where: str      # the review's words the scorer matched, "" when it gave none


@dataclass(frozen=True)
class OutsideFinding:
    finding: str
    file: str       # "" when the scorer gave none


@dataclass(frozen=True)
class ScorerScore:
    blind_id: str
    verdict: str    # PASS, FAIL or UNKNOWN (the scorer's "none")
    defects: list[ScorerDefect] = field(default_factory=list)
    blocking_outside_answer: list[OutsideFinding] = field(default_factory=list)
    notes: str = ""

    @property
    def defects_found(self) -> int:
        return sum(1 for d in self.defects if d.found)


@dataclass(frozen=True)
class KeyRow:
    blind_id: str
    run: str
    case: str


def read_blind_key(scores_dir: str | Path) -> list[KeyRow]:
    """DIR/blind-key.csv's rows. Raises OSError when it cannot be opened and ValueError when it is not UTF-8 CSV
    or lacks a column; report.py turns either into exit 2 before anything is written."""
    path = Path(scores_dir) / KEY_FILE
    try:
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in KEY_COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(f"{path}: missing column(s) {', '.join(missing)}")
            # A short row leaves its missing fields None; they read as "" and fail the checks in join_scores.
            return [KeyRow(*(str(row.get(c) or "") for c in KEY_COLUMNS)) for row in reader]
    except csv.Error as e:
        raise ValueError(f"{path}: {e}") from e


def _unfence(text: str) -> str:
    """The scorer text without a Markdown code fence: when the first line starts with ``` it is dropped, and so is
    a last line that is ```."""
    lines = text.strip().splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
    return "\n".join(lines)


def _opt_str(obj: dict, key: str, where: str) -> str:
    v = obj.get(key, "")
    if not isinstance(v, str):
        raise ScoreError(f"{where}{key} is not a string")
    return v


def _is_int(v: object) -> bool:
    # bool is a subclass of int in Python; a `true` where a defect number belongs is not a number.
    return isinstance(v, int) and not isinstance(v, bool)


def parse_score(text: str, blind_id: str) -> ScorerScore:
    """One score file's text -> ScorerScore. Raises ScoreError with the reason when the file is not the wrapper
    (or the bare scorer JSON) in the form described in the module docstring."""
    try:
        obj = json.loads(text)
    except ValueError as e:
        raise ScoreError(f"not JSON ({e})") from e
    if not isinstance(obj, dict):
        raise ScoreError("not a JSON object")
    if obj.get("is_error") is True:
        raise ScoreError("the scorer call reported is_error")
    if isinstance(obj.get("result"), str):
        try:
            inner = json.loads(_unfence(obj["result"]))
        except ValueError as e:
            raise ScoreError(f"result text is not JSON ({e})") from e
    elif "result" not in obj and "verdict" in obj and "defects" in obj:
        inner = obj
    else:
        raise ScoreError("neither a wrapper with a result string nor the scorer's JSON")
    if not isinstance(inner, dict):
        raise ScoreError("scorer JSON is not an object")

    word = inner.get("verdict")
    if not isinstance(word, str) or word.upper() not in VERDICTS:
        raise ScoreError(f"verdict {word!r} is not PASS, FAIL or none")
    defects_raw = inner.get("defects")
    if not isinstance(defects_raw, list):
        raise ScoreError("defects is not a list")
    defects = []
    for i, d in enumerate(defects_raw):
        if not isinstance(d, dict):
            raise ScoreError(f"defects[{i}] is not an object")
        if not _is_int(d.get("n")):
            raise ScoreError(f"defects[{i}].n is not an integer")
        if not isinstance(d.get("found"), bool):
            raise ScoreError(f"defects[{i}].found is not true or false")
        defects.append(ScorerDefect(n=d["n"], found=d["found"], where=_opt_str(d, "where", f"defects[{i}].")))
    outside_raw = inner.get("blocking_outside_answer", [])
    if not isinstance(outside_raw, list):
        raise ScoreError("blocking_outside_answer is not a list")
    outside = []
    for i, o in enumerate(outside_raw):
        if not isinstance(o, dict):
            raise ScoreError(f"blocking_outside_answer[{i}] is not an object")
        if not isinstance(o.get("finding"), str):
            raise ScoreError(f"blocking_outside_answer[{i}].finding is not a string")
        outside.append(OutsideFinding(finding=o["finding"],
                                      file=_opt_str(o, "file", f"blocking_outside_answer[{i}].")))
    return ScorerScore(blind_id=blind_id, verdict=VERDICTS[word.upper()], defects=defects,
                       blocking_outside_answer=outside, notes=_opt_str(inner, "notes", ""))


def fit_reason(score: ScorerScore, answer: dict) -> str | None:
    """Why the score does not fit the answer, or None when it does. The only check: its defect numbers must be
    exactly 1..len(answer defects), each once; a score that fails it is not counted. The scorer's output does not
    record which answers file it read, so a changed or reordered answers file with the same defect count for the
    case is NOT detected: --answers must be the file the scorer was given."""
    total = len(answer.get("defects") or [])
    ns = [d.n for d in score.defects]
    if len(ns) != len(set(ns)):
        return f"defect number repeated ({sorted(ns)})"
    if set(ns) != set(range(1, total + 1)):
        return f"defect numbers {sorted(ns)} are not 1..{total}, the answer's {total} defect(s)"
    return None


def join_scores(scores_dir: str | Path, key_rows: list[KeyRow],
                scored_runs: list[tuple[Run, dict]]) -> dict[str, ScorerScore | str]:
    """For each (run, answer) we score: its ScorerScore, or the reason it is not yet scored. Key rows and score
    files for runs not in scored_runs are ignored. A path is only ever built from a blind id that is a plain
    name."""
    rows_by_run: dict[str, list[KeyRow]] = {}
    for row in key_rows:
        rows_by_run.setdefault(row.run, []).append(row)
    scores = Path(scores_dir) / "scores"
    out: dict[str, ScorerScore | str] = {}
    for run, answer in scored_runs:
        rows = rows_by_run.get(run.run_id, [])
        if not rows:
            out[run.run_id] = NO_KEY_ROW
            continue
        if len(rows) > 1:
            out[run.run_id] = f"{len(rows)} blind-key rows for the run"
            continue
        row = rows[0]
        if row.case != run.case:
            out[run.run_id] = f"blind-key case {row.case!r} differs from the run's case {run.case!r}"
            continue
        if not BLIND_ID_RE.fullmatch(row.blind_id):
            out[run.run_id] = f"blind id {row.blind_id!r} is not a plain name"
            continue
        path = scores / f"{row.blind_id}.json"
        if not path.is_file():
            raw = " (only a .raw: the scorer call did not finish)" if (scores / f"{row.blind_id}.raw").exists() \
                else ""
            out[run.run_id] = f"no score file scores/{row.blind_id}.json{raw}"
            continue
        try:
            score = parse_score(path.read_text(encoding="utf-8"), row.blind_id)
        # ValueError covers ScoreError and a file that is not UTF-8 (UnicodeDecodeError).
        except (OSError, ValueError) as e:
            out[run.run_id] = f"unreadable score file scores/{row.blind_id}.json: {e}"
            continue
        why = fit_reason(score, answer)
        out[run.run_id] = f"score does not fit the answer: {why}" if why else score
    return out
