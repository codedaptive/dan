"""The records that show a helper gone (SPEC-api-retry-wait-2026-12-02 §4.4, dead), and what a record was. Beside
these, helper_state counts Claude Code's meta "finished": true as dead only for a helper closed with no last answer
that ends its turn: a closed helper that answered last has handed back."""
import json
from pathlib import Path

from dan.policy.read_budget import ReadBudget
from dan.transcripts.read_tail import read_tail
from dan.transcripts.record_text import blocks, interrupted

TAIL = 4_000_000


def _helper_tail(files, path: Path, reads: dict | None) -> list[str] | None:
    """The transcript's last TAIL lines; [] when it does not exist. With reads: charged to the tick's budget, an
    unchanged tail a deferred judgment already paid for is reused, a failed read defers the judgment the first time
    at a signature (ReadBudget.fail), and a failed read again at that signature gives None, unreadable."""
    if reads is None:
        return read_tail(files, path, TAIL) or []
    try:
        info = files.info(path)
    except OSError:
        return []
    signature = (info.size, info.mtime_ns)
    paid = ReadBudget.paid(reads, path, signature)
    if paid is not None:
        return paid
    ReadBudget.require(reads, min(info.size, TAIL))
    lines = read_tail(files, path, TAIL)
    if lines is None:
        ReadBudget.fail(reads, ("tail", path), signature)
        return None
    ReadBudget.read_ok(reads, ("tail", path))
    ReadBudget.pay(reads, path, signature, lines)
    return lines


def _stopped(files, folder: Path, agent: str, parent: str | None, stops=None, reads=None) -> bool | None:
    """Whether the TaskStop source (its parent helper's transcript, else its session's) holds a TaskStop naming this
    helper, sharing candidate lines by source for one pass; None when that source could not be read (_helper_tail)."""
    source = folder / f"agent-{parent}.jsonl" if parent else folder.parent.with_suffix(".jsonl")
    if stops is None:
        stops = {}
    if source not in stops:
        lines = _helper_tail(files, source, reads)
        stops[source] = None if lines is None else [line for line in lines if "TaskStop" in line]
    if stops[source] is None:
        return None
    return any(agent in line and _stops(line, agent) for line in stops[source])


def _stops(line: str, agent: str) -> bool:
    try:
        r = json.loads(line)
    except ValueError:
        return False
    return isinstance(r, dict) and any(
        b.get("name") == "TaskStop" and agent in ((b.get("input") or {}).get("task_id"),
                                                  (b.get("input") or {}).get("shell_id"))
        for b in blocks(r, "tool_use"))


def _before(files, path: Path, started_at) -> bool:
    """The helper's transcript was last written before the session's current start."""
    if started_at is None:
        return False
    try:
        return files.info(path).mtime < started_at
    except OSError:
        return False


def _what(r: dict | None) -> str | None:
    """What a record was: answer, tool call <name>, tool result, api-request, interrupt, prompt, or its type."""
    if not r:
        return None
    kind = r.get("type")
    if kind == "assistant":
        calls = blocks(r, "tool_use")
        return f"tool call {calls[-1].get('name')}" if calls else "answer"
    if kind == "user":
        if interrupted(r):
            return "interrupt"
        return "tool result" if blocks(r, "tool_result") else "prompt"
    return kind
