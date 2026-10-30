"""Shared fixtures for the replay-report tests.

Puts model/reporting on sys.path so the tests import `replay_report` and `report` without an install, and
builds synthetic run folders in tmp_path. Nothing here reads /private/tmp or Designer-Model's folders: every run
folder, answers file, pricing file and scorer out dir is written under the test's own tmp_path. The runs folder is named `runs/`, never `run/`
(the repo's .gitignore ignores `run/`).
"""
import json
import sys
from pathlib import Path

import pytest

ZONE = Path(__file__).resolve().parent.parent
if str(ZONE) not in sys.path:
    sys.path.insert(0, str(ZONE))

# A realistic fingerprint shape: 64 hex characters (sha256), so the 8-character prefix used in setup labels
# and the 8+ hex redaction rule are both exercised.
FP_A = "3f9a1c7e5b2d4f6081a3c5e7f9b1d3e5a7c9e1f3b5d7f9a1c3e5b7d9f1a3c5e7"
FP_B = "b7d9f1a3c5e7a9c1e3f5b7d9a1c3e5f7b9d1f3a5c7e9b1d3f5a7c9e1b3d5f7a9"
MODEL_A = "claude-opus-5-5[1m]"
MODEL_B = "gpt-6.1-sol(max)"


def run_id(case: str, stamp: str, hex6: str) -> str:
    """Run id in the runner's form: rr-<case>-<YYYYMMDDTHHMMSSZ>-<6 hex>."""
    return f"rr-{case}-{stamp}-{hex6}"


def _write_run(runs_dir: Path, rid: str, *, case: str, final_text: str | None, fingerprint: str = FP_A,
               model: str | None = MODEL_A, effort_label: str = "high", status: str = "normal",
               returncode: int = 0, elapsed_s: float = 61.5, num_turns: int | None = 7,
               result_json: bool = True, extra_stream_lines: tuple[str, ...] = (),
               subagent_model: str = "claude-haiku-4-5") -> Path:
    """One run folder. final_text None means the stream has no result event."""
    d = runs_dir / rid
    d.mkdir(parents=True)
    (d / "command.json").write_text(json.dumps({"argv": ["claude", "-p", "review"], "cwd": "/x"}) + "\n")
    lines = []
    if model is not None:
        lines.append(json.dumps({"type": "system", "subtype": "init", "model": model, "session_id": "s1"}))
    lines.append(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "working"}]}}))
    lines.extend(extra_stream_lines)
    if final_text is not None:
        ev = {"type": "result", "subtype": "success", "result": final_text,
              # modelUsage lists the subagents' models too; the model label must come from the init event.
              "modelUsage": {subagent_model: {"inputTokens": 10}, (model or "m"): {"inputTokens": 900}}}
        if num_turns is not None:
            ev["num_turns"] = num_turns
        lines.append(json.dumps(ev))
    (d / "stream.jsonl").write_text("\n".join(lines) + "\n")
    (d / "stderr.log").write_text("")
    if result_json:
        (d / "result.json").write_text(json.dumps({
            "status": status, "returncode": returncode, "elapsed_s": elapsed_s, "fingerprint": fingerprint,
            "case": case, "effort_label": effort_label}) + "\n")
    return d


@pytest.fixture
def runs_dir(tmp_path: Path) -> Path:
    d = tmp_path / "runs"
    d.mkdir()
    return d


@pytest.fixture
def make_run(runs_dir: Path):
    """make_run(rid, case=..., final_text=..., **opts) -> folder path, written under runs_dir."""
    def _make(rid: str, **kw) -> Path:
        return _write_run(runs_dir, rid, **kw)
    return _make


@pytest.fixture
def write_answers(tmp_path: Path):
    """write_answers({case: {"expected_verdict": ..., "defects": [...]}}) -> path of answers.json."""
    def _write(answers: dict) -> Path:
        p = tmp_path / "answers.json"
        p.write_text(json.dumps({"schema": 1, "answers": answers}))
        return p
    return _write


@pytest.fixture
def write_pricing(tmp_path: Path):
    """write_pricing([row, ...], running=[...]) -> path of replay-pricing.json in model-cost-analysis's shape."""
    def _write(rows: list[dict], running: list | None = None) -> Path:
        p = tmp_path / "replay-pricing.json"
        p.write_text(json.dumps({"schema": 1, "generated_at": "2026-10-30T09:00:00Z", "runs": rows,
                                 "running": running or [], "nothing_to_price": [], "extra_key": {"ignored": 1}}))
        return p
    return _write


def price_row(rid: str, cost: float | None, *, complete: bool = True, num_turns: int = 7,
              model_time_s: float = 40.25, tool_time_s: float = 12.5) -> dict:
    return {"run": rid, "cost_usd": cost, "cost_complete": complete,
            "turns": {"num_turns": num_turns, "assistant_calls": num_turns + 2},
            "model_time_s": model_time_s, "tool_time_s": tool_time_s,
            "time_range": {"start": "2026-10-30T07:14:07Z", "end": "2026-10-30T07:15:09Z"},
            "by_model": {"claude-opus-5-5": {"cost_usd": cost}}}


def scorer_json(found: list[bool], verdict: str = "FAIL", outside: tuple[tuple[str, str], ...] = (),
                notes: str = "") -> dict:
    """The blind scorer's JSON in replay_score_prompts.py's form; defect n is 1-based."""
    return {"verdict": verdict,
            "defects": [{"n": n, "found": f, "where": f"words for defect {n}" if f else ""}
                        for n, f in enumerate(found, 1)],
            "blocking_outside_answer": [{"finding": t, "file": fl} for t, fl in outside],
            "notes": notes}


def wrapper(inner: dict, fence: str | None = "```json") -> str:
    """A score file as replay_score.sh leaves it: `claude -p --output-format json`'s wrapper, the scorer's JSON
    inside its `result` string, fenced when fence is given."""
    text = json.dumps(inner, indent=1)
    if fence is not None:
        text = f"{fence}\n{text}\n```"
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": text,
                       "num_turns": 1, "total_cost_usd": 0.1})


@pytest.fixture
def write_scores(tmp_path: Path):
    """write_scores([(blind_id, run, case), ...], {blind_id: dict | str}) -> the scorer out dir, written under
    tmp_path/scorer: blind-key.csv by the csv module, and scores/<blind id>.json for each file (a dict is the
    scorer's JSON and is wrapped with a ```json fence; a str is written as it stands)."""
    import csv

    def _write(key_rows: list[tuple[str, str, str]], files: dict[str, dict | str] | None = None) -> Path:
        d = tmp_path / "scorer"
        (d / "scores").mkdir(parents=True, exist_ok=True)
        with (d / "blind-key.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["blind_id", "run", "case"])
            w.writerows(key_rows)
        for bid, content in (files or {}).items():
            text = wrapper(content) if isinstance(content, dict) else content
            (d / "scores" / f"{bid}.json").write_text(text, encoding="utf-8")
        return d
    return _write


@pytest.fixture
def run_from_text(make_run, runs_dir):
    """run_from_text(text, case="cr-01", **opts) -> the Run that load_runs builds from a one-run folder."""
    counter = {"n": 0}

    def _one(text: str, case: str = "cr-01", **kw):
        from replay_report.runs import load_runs
        counter["n"] += 1
        rid = run_id(case, f"20261030T0714{counter['n']:02d}Z", f"{counter['n']:06x}")
        make_run(rid, case=case, final_text=text, **kw)
        rs = load_runs(runs_dir)
        return next(r for r in rs.normal if r.run_id == rid)
    return _one
