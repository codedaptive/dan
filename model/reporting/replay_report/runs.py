"""Load reviewer-replay run folders, read-only.

A run folder `<runs>/<run_id>/` holds result.json (written when the run ends), command.json, stream.jsonl (claude
stream-json, one JSON object per line) and stderr.log. load_runs sorts every folder into one of three lists:

- normal: result.json status "normal" and the stream carries a `result` event;
- excluded: any other status (reason "<status> (returncode <n>)", or "<status>" when there is no returncode),
  or a normal status with no `result` event (reason "no result event"), or an unreadable result.json;
- running: no result.json yet. Nothing else of such a folder is read.

A run's final_text is the result event's `result` text ("" when it is not text). When that text is non-empty and
VERDICT_RE does not match it, and some top-level `assistant` event (no truthy `parent_tool_use_id`) has a text
content block VERDICT_RE matches, final_text is the last such block instead: a reviewer can end on a postscript
written after a background task ("The FAIL verdict is unchanged."), after the labelled review. This matches
Designer-Model's replay_collect.py, except that VERDICT_RE here is this package's, so the fallback and
score.extract_verdict agree on what a label is.

Nothing is ever written under the runs dir.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

# Copied from model/benchmarks/reviewer-replay/extract.py:73 (VERDICT_RE), so the report reads a stated verdict
# the way the harness does. Only VERDICT_RE is copied: score.py's fallbacks are its own (extract.py's "any FAIL in
# the first 600 chars" fallback is not used). Not imported because reviewer-replay is another lane's folder, not
# an importable package. It lives here, not in score.py, because the final_text fallback in load_runs needs it and
# score.py already imports this module.
VERDICT_RE = re.compile(r"VERDICT\W{0,6}([A-Z][A-Z \-]+)|\*\*Overall verdict:\s*([A-Z ]+)")

# The harness stamps each run id with its UTC start: rr-<case>-<YYYYMMDDTHHMMSSZ>-<6 hex>.
STAMP_RE = re.compile(r"-(\d{8}T\d{6}Z)-")


@dataclass
class Run:
    run_id: str
    case: str
    effort_label: str
    fingerprint: str
    status: str
    returncode: int | None
    elapsed_s: float | None
    model: str            # the stream's init event `model`; "?" when the stream has none
    final_text: str       # the result event's `result` ("" when it is not text), or the last labelled top-level
                          # message when that text is non-empty and VERDICT_RE does not match it (module docstring)
    num_turns: int | None
    started: datetime | None


@dataclass
class RunSet:
    normal: list[Run] = field(default_factory=list)
    excluded: list[tuple[str, str]] = field(default_factory=list)
    running: list[str] = field(default_factory=list)


def parse_run_stamp(run_id: str) -> datetime | None:
    """The run id's start stamp as an aware UTC datetime, or None when the id carries no stamp."""
    m = STAMP_RE.search(run_id)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _read_stream(path: Path) -> tuple[str | None, dict | None, str]:
    """(init model, last result event, last labelled top-level text) from stream.jsonl. The third is the text of
    the last text content block, read block by block, of an `assistant` event with no truthy `parent_tool_use_id`
    that VERDICT_RE matches; "" when there is none. Lines that are not JSON objects are skipped."""
    model = None
    result = None
    labelled = ""
    try:
        fh = path.open("r", encoding="utf-8", errors="replace")
    except OSError:
        return None, None, ""
    with fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(ev, dict):
                continue
            # The model label comes from the init event only: the result event's modelUsage also lists the
            # models of any subagents the run started, so it cannot name the run's own model.
            if ev.get("type") == "system" and ev.get("subtype") == "init" and model is None:
                m = ev.get("model")
                if isinstance(m, str) and m:
                    model = m
            elif ev.get("type") == "assistant" and not ev.get("parent_tool_use_id"):
                # Top-level messages only: a subagent's "VERDICT: PASS" is not the reviewer's verdict.
                msg = ev.get("message")
                content = msg.get("content") if isinstance(msg, dict) else None
                for block in content if isinstance(content, list) else ():
                    if not isinstance(block, dict) or block.get("type") != "text":
                        continue
                    t = block.get("text")
                    if isinstance(t, str) and VERDICT_RE.search(t):
                        labelled = t
            elif ev.get("type") == "result":
                result = ev
    return model, result, labelled


def load_runs(runs_dir: str | Path) -> RunSet:
    runs_dir = Path(runs_dir)
    rs = RunSet()
    for d in sorted(runs_dir.iterdir(), key=lambda p: p.name):
        if not d.is_dir():
            continue
        rid = d.name
        rj = d / "result.json"
        if not rj.is_file():
            rs.running.append(rid)
            continue
        try:
            res = json.loads(rj.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            rs.excluded.append((rid, "unreadable result.json"))
            continue
        if not isinstance(res, dict):
            rs.excluded.append((rid, "unreadable result.json"))
            continue
        status = str(res.get("status", "?"))
        rc = res.get("returncode")
        if status != "normal":
            rs.excluded.append((rid, f"{status} (returncode {rc})" if rc is not None else status))
            continue
        model, result, labelled = _read_stream(d / "stream.jsonl")
        if result is None:
            rs.excluded.append((rid, "no result event"))
            continue
        text = result.get("result")
        text = text if isinstance(text, str) else ""
        # A run can end on a postscript written after a background task finished ("The FAIL verdict is
        # unchanged."), so the result text carries no label and the review is an earlier top-level message.
        # Same guard as Designer-Model's replay_collect.py: an empty result text is never replaced.
        if text and labelled and not VERDICT_RE.search(text):
            text = labelled
        turns = result.get("num_turns")
        rs.normal.append(Run(
            run_id=rid,
            case=str(res.get("case", "?")),
            effort_label=str(res.get("effort_label", "?")),
            fingerprint=str(res.get("fingerprint", "?")),
            status=status,
            returncode=rc if isinstance(rc, int) else None,
            elapsed_s=res.get("elapsed_s") if isinstance(res.get("elapsed_s"), (int, float)) else None,
            model=model or "?",
            final_text=text,
            num_turns=turns if isinstance(turns, int) and not isinstance(turns, bool) else None,
            started=parse_run_stamp(rid),
        ))
    rs.normal.sort(key=lambda r: r.run_id)
    return rs
