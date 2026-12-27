"""The records that show a helper gone (SPEC-api-retry-wait-2026-12-02 §4.4, dead), and what a record was. Beside
these, helper_state counts Claude Code's meta "finished": true as dead only for a helper closed with no last answer
that ends its turn: a closed helper that answered last has handed back."""
import json
from pathlib import Path

from dan.transcripts.read_tail import read_tail
from dan.transcripts.record_text import blocks, interrupted

TAIL = 4_000_000


def _stopped(files, folder: Path, agent: str, parent: str | None) -> bool:
    """The last TAIL bytes of its session's transcript (or its parent helper's, for a nested one) hold a TaskStop
    naming its id."""
    source = folder / f"agent-{parent}.jsonl" if parent else folder.parent.with_suffix(".jsonl")
    return any("TaskStop" in line and agent in line and _stops(line, agent)
               for line in read_tail(files, source, TAIL) or [])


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
