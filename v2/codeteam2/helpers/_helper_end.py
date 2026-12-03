"""The records that show a helper gone (SPEC-api-retry-wait-2026-12-02 §4.4, dead), and what a record was. Beside
these, helper_state counts Claude Code's meta "finished": true as dead only for a helper closed with no last answer
that ends its turn: a closed helper that answered last has handed back."""
import json
from pathlib import Path

from ._record_text import _blocks, _text

INTERRUPT = "[Request interrupted by user"


def _interrupted(r: dict | None) -> bool:
    """The record is Claude Code's interrupt entry."""
    return bool(r) and r.get("type") == "user" and _text(r).startswith(INTERRUPT)


def _stopped(folder: Path, agent: str, parent: str | None) -> bool:
    """Its session's transcript (or its parent helper's, for a nested one) holds a TaskStop naming its id."""
    source = folder / f"agent-{parent}.jsonl" if parent else folder.parent.with_suffix(".jsonl")
    try:
        with open(source, encoding="utf-8", errors="ignore") as f:
            for line in f:
                if "TaskStop" in line and agent in line and _stops(line, agent):
                    return True
    except OSError:
        pass
    return False


def _stops(line: str, agent: str) -> bool:
    try:
        r = json.loads(line)
    except ValueError:
        return False
    return isinstance(r, dict) and any(
        b.get("name") == "TaskStop" and agent in ((b.get("input") or {}).get("task_id"),
                                                  (b.get("input") or {}).get("shell_id"))
        for b in _blocks(r, "tool_use"))


def _before(path: Path, started_at) -> bool:
    """The helper's transcript was last written before the session's current start."""
    if started_at is None:
        return False
    try:
        return path.stat().st_mtime < started_at
    except OSError:
        return False


def _what(r: dict | None) -> str | None:
    """What a record was: answer, tool call <name>, tool result, api-request, interrupt, prompt, or its type."""
    if not r:
        return None
    kind = r.get("type")
    if kind == "assistant":
        calls = _blocks(r, "tool_use")
        return f"tool call {calls[-1].get('name')}" if calls else "answer"
    if kind == "user":
        if _interrupted(r):
            return "interrupt"
        return "tool result" if _blocks(r, "tool_result") else "prompt"
    return kind
