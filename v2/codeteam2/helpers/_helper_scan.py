"""_scan: one pass over a helper's transcript lines, gathering the records helper_state decides from
(SPEC-api-retry-wait-2026-12-02 §4.4)."""
import json
import re
from dataclasses import dataclass, field

from ._record_text import _blocks, _blocks_text

# Claude Code's tool-result wording for a command left running and for a helper started in the background.
_COMMAND = re.compile(r"running in background with ID: ([\w-]+)|moved to the background \(ID: ([\w-]+)\)")
_AGENT = re.compile(r"agentId: ([\w-]+)")
_TASK = re.compile(r"<task-id>([\w-]+)</task-id>")
_DONE = re.compile(r"<status>(?:completed|failed|killed)</status>")


@dataclass
class Scan:
    calls: dict = field(default_factory=dict)       # tool_use id -> (its record, its tool_use block)
    results: dict = field(default_factory=dict)     # tool_use id -> its result's text
    launched: list = field(default_factory=list)    # ("command" | "helper", task or agent id, tool_use id)
    finished: set = field(default_factory=set)      # task ids a notification shows finished
    handback: bool = False
    last: dict | None = None                        # the last record
    answered: bool = False                          # the last turn is an answer: see _opens_turn
    last_message: dict | None = None                # the last user or assistant record


def _finished(line: str) -> set:
    """The task ids of the finished-task notifications in one raw transcript line."""
    out = set()
    for chunk in line.split("<task-notification>")[1:]:
        task = _TASK.search(chunk)
        if task and _DONE.search(chunk):
            out.add(task.group(1))
    return out


def _opens_turn(r: dict, line: str) -> bool:
    """A record that starts a turn after an answer: a prompt or tool result, a task notification (Claude Code writes
    some as attachments), or a request to the API. Other attachments, system lines and api-request-blob do not."""
    return r.get("type") in ("user", "api-request") or "<task-notification>" in line


def _assistant(s: Scan, r: dict) -> None:
    s.last_message = r
    s.answered = not _blocks(r, "tool_use")
    for b in _blocks(r, "tool_use"):
        s.calls[b.get("id")] = (r, b)
        s.handback = s.handback or b.get("name") == "SubagentHandback"


def _user(s: Scan, r: dict) -> None:
    s.last_message = r
    for b in _blocks(r, "tool_result"):
        tool, text = b.get("tool_use_id"), _blocks_text(b.get("content"))
        s.results[tool] = text
        if m := _COMMAND.search(text):
            s.launched.append(("command", m.group(1) or m.group(2), tool))
        elif "Async agent launched" in text and (m := _AGENT.search(text)):
            s.launched.append(("helper", m.group(1), tool))


def _scan(lines) -> Scan:
    s = Scan()
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict):
            continue
        s.last = r
        if "<task-notification>" in line:
            s.finished |= _finished(line)
        if r.get("type") == "assistant":
            _assistant(s, r)
        else:
            s.answered = s.answered and not _opens_turn(r, line)
            if r.get("type") == "user":
                _user(s, r)
    return s
