"""helper_state: what a helper agent is, read from its records and its session's (SPEC-api-retry-wait-2026-12-02
§4.4). Never from processes or its work folder: a helper runs inside its session's own `claude` process."""
from pathlib import Path

from dan.model.records import Scan
from dan.team._helper_end import TAIL as TAIL, _before, _helper_tail, _stopped, _what
from dan.team._helper_waits import _running, _waits_on
from dan.team.helper_meta import helper_meta
from dan.timefmt.epoch import epoch
from dan.transcripts.helper_scan import scan_helper
from dan.transcripts.record_text import blocks, interrupted


def helper_state(files, folder, agent, started_at=None, _seen=frozenset(), stops=None, reads=None) -> dict:
    """{state, since, waits_on, last_at, last_what, stopped} for helper `agent` of the `subagents` folder `folder`
    (its session's transcript is `folder.parent.with_suffix(".jsonl")`); `started_at` is the session's current
    start. State, the first that holds: "handed back", "dead", "retry wait", "blocked", "quiet". Handed back is a
    SubagentHandback, or a last answer that ends its turn when nothing it started still runs or Claude Code has
    closed it (meta "finished": true), whatever it left running. Dead's "finished": true thus means closed with no
    such answer; a closed helper is never blocked. Quiet time never makes a helper dead: only a record of its end
    does. `_seen` guards the walk into helpers of its own; `stops` shares TaskStop lines across that walk. With
    `reads`, refused or failed tail reads defer the judgment. On retry, unchanged tails already paid for are reused.
    Its own transcript failing to read again at the same signature makes the helper quiet, with nothing known of it
    and `unread` True, never dead; a TaskStop source failing so leaves the other dead records to judge it (dead,
    `stopped` None: whether the session stopped it is unknown), and quiet and unread when none holds."""
    folder = Path(folder)
    path = folder / f"agent-{agent}.jsonl"
    lines = _helper_tail(files, path, reads)
    if lines is None:
        return _unread()
    s = scan_helper(lines)
    seen = _seen | {agent}

    def state_of(child):
        return "quiet" if child in seen else helper_state(files, folder, child, started_at, seen, stops, reads)["state"]

    last_at = epoch(s.last.get("timestamp")) if s.last else None
    out = {"state": "quiet", "since": None, "waits_on": None, "last_at": last_at, "last_what": _what(s.last),
           "stopped": False}
    meta = helper_meta(files, folder, agent)
    closed = meta.get("finished") is True
    running = _running(s, state_of) if s.answered and not closed else []
    if s.handback or (s.answered and (closed or not running)):
        return {**out, "state": "handed back"}
    stopped = _stopped(files, folder, agent, meta.get("parentAgentId"), stops, reads)
    if stopped:
        return {**out, "state": "dead", "stopped": True}
    if interrupted(s.last) or closed or _before(files, path, started_at):
        return {**out, "state": "dead", "stopped": stopped}
    if stopped is None:
        return _unread()
    if last_at is not None and s.last.get("type") == "api-request" and all(tool in s.results for tool in s.calls):
        return {**out, "state": "retry wait", "since": last_at}
    tool, child = _open_call(s) or (running[0] if running else (None, None))
    if tool is None:
        return {**out, "since": last_at}
    return {**out, "state": "blocked", "since": epoch(s.calls[tool][0].get("timestamp")) if tool in s.calls else None,
            "waits_on": _waits_on(files, folder, s, tool, child, state_of)}


def _open_call(s: Scan) -> tuple[str, None] | None:
    """(tool_use id, None) of the tool call the transcript ends on when it has no result yet."""
    if not s.last_message or s.last_message.get("type") != "assistant":
        return None
    open_ids = [b.get("id") for b in blocks(s.last_message, "tool_use") if b.get("id") not in s.results]
    return (open_ids[-1], None) if open_ids else None


def _unread() -> dict:
    """The answer for a helper whose records could not be read: quiet, nothing known, never dead."""
    return {"state": "quiet", "since": None, "waits_on": None, "last_at": None, "last_what": None, "stopped": False,
            "unread": True}
