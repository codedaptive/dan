"""helper_state: what a helper agent is, read from its records and its session's (SPEC-api-retry-wait-2026-12-02
§4.4). Never from processes or its work folder: a helper runs inside its session's own `claude` process."""
from pathlib import Path

from ._helper_end import _before, _interrupted, _stopped, _what
from ._helper_scan import Scan, _scan
from ._helper_waits import _running, _waits_on
from ._record_text import _blocks
from .helper_meta import helper_meta
from .record_epoch import _epoch
from .tail_lines import _tail_lines

# A lead's transcript runs to a few MB; the tail bounds a read the loop repeats each minute while the helper lives.
TAIL = 4_000_000


def helper_state(folder, agent, started_at=None, _seen=frozenset()) -> dict:
    """{state, since, waits_on, last_at, last_what, stopped} for helper `agent` of the `subagents` folder `folder`
    (its session's transcript is `folder.parent.with_suffix(".jsonl")`); `started_at` is the session's current
    start. State, the first that holds: "handed back", "dead", "retry wait", "blocked", "quiet". Quiet time never
    makes a helper dead: only a record of its end does. `_seen` guards the walk into helpers of its own."""
    folder = Path(folder)
    path = folder / f"agent-{agent}.jsonl"
    s = _scan(_tail_lines(path, TAIL) or [])
    seen = _seen | {agent}

    def state_of(child):
        return "quiet" if child in seen else helper_state(folder, child, started_at, seen)["state"]

    last_at = _epoch(s.last) if s.last else None
    out = {"state": "quiet", "since": None, "waits_on": None, "last_at": last_at, "last_what": _what(s.last),
           "stopped": False}
    ended = s.last_assistant is not None and not _blocks(s.last_assistant, "tool_use")
    running = _running(s, state_of) if ended else []
    if s.handback or (ended and not running):
        return {**out, "state": "handed back"}
    meta = helper_meta(folder, agent)
    if _stopped(folder, agent, meta.get("parentAgentId")):
        return {**out, "state": "dead", "stopped": True}
    if _interrupted(s.last) or meta.get("finished") is True or _before(path, started_at):
        return {**out, "state": "dead"}
    if last_at is not None and s.last.get("type") == "api-request" and all(tool in s.results for tool in s.calls):
        return {**out, "state": "retry wait", "since": last_at}
    tool, child = _open_call(s) or (running[0] if running else (None, None))
    if tool is None:
        return {**out, "since": last_at}
    return {**out, "state": "blocked", "since": _epoch(s.calls[tool][0]) if tool in s.calls else None,
            "waits_on": _waits_on(folder, s, tool, child, state_of)}


def _open_call(s: Scan) -> tuple[str, None] | None:
    """(tool_use id, None) of the tool call the transcript ends on when it has no result yet."""
    if not s.last_message or s.last_message.get("type") != "assistant":
        return None
    open_ids = [b.get("id") for b in _blocks(s.last_message, "tool_use") if b.get("id") not in s.results]
    return (open_ids[-1], None) if open_ids else None
