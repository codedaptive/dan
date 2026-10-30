"""Load reviewer-replay run folders, read-only.

A run folder `<runs>/<run_id>/` holds result.json (written when the run ends), command.json, stream.jsonl (claude
stream-json, one JSON object per line) and stderr.log. load_runs sorts every folder into one of three lists:

- normal: result.json status "normal" and the stream carries a `result` event;
- excluded: any other status (reason "<status> (returncode <n>)", or "<status>" when there is no returncode),
  or a normal status with no `result` event (reason "no result event"), or an unreadable result.json;
- running: no result.json yet. Nothing else of such a folder is read.

Nothing is ever written under the runs dir.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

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
    final_text: str       # the result event's `result`; "" when it is not text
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


def _read_stream(path: Path) -> tuple[str | None, dict | None]:
    """(init model, last result event) from stream.jsonl. Lines that are not JSON objects are skipped."""
    model = None
    result = None
    try:
        fh = path.open("r", encoding="utf-8", errors="replace")
    except OSError:
        return None, None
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
            elif ev.get("type") == "result":
                result = ev
    return model, result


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
        model, result = _read_stream(d / "stream.jsonl")
        if result is None:
            rs.excluded.append((rid, "no result event"))
            continue
        text = result.get("result")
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
            final_text=text if isinstance(text, str) else "",
            num_turns=turns if isinstance(turns, int) and not isinstance(turns, bool) else None,
            started=parse_run_stamp(rid),
        ))
    rs.normal.sort(key=lambda r: r.run_id)
    return rs
