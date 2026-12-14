"""scan_helper: one pass over a helper's transcript lines, gathering the records helper_state decides from
(SPEC-api-retry-wait-2026-12-02 §4.4)."""
import json
import re

from dan.model.records import Scan, TranscriptRecord
from dan.transcripts.record_text import blocks, blocks_text

# Claude Code's tool-result wording for a command left running and for a helper started in the background.
_COMMAND = re.compile(r"running in background with ID: ([\w-]+)|moved to the background \(ID: ([\w-]+)\)")
_AGENT = re.compile(r"agentId: ([\w-]+)")
_TASK = re.compile(r"<task-id>([\w-]+)</task-id>")
_DONE = re.compile(r"<status>(?:completed|failed|killed)</status>")


def _finished(line: str) -> set:
    """The task ids of the finished-task notifications in one raw transcript line."""
    out = set()
    for chunk in line.split("<task-notification>")[1:]:
        task = _TASK.search(chunk)
        if task and _DONE.search(chunk):
            out.add(task.group(1))
    return out


def _opens_turn(r: TranscriptRecord, line: str) -> bool:
    """A record that starts a turn after an answer: a prompt or tool result, a task notification (Claude Code writes
    some as attachments), or a request to the API. Other attachments, system lines and api-request-blob do not."""
    return r.get("type") in ("user", "api-request") or "<task-notification>" in line


def _assistant(s: Scan, r: TranscriptRecord) -> None:
    s.last_message = r
    s.answered = not blocks(r, "tool_use")
    for b in blocks(r, "tool_use"):
        s.calls[b.get("id")] = (r, b)
        s.handback = s.handback or b.get("name") == "SubagentHandback"


def _user(s: Scan, r: TranscriptRecord) -> None:
    s.last_message = r
    for b in blocks(r, "tool_result"):
        tool, text = b.get("tool_use_id"), blocks_text(b.get("content"))
        s.results[tool] = text
        if m := _COMMAND.search(text):
            s.launched.append(("command", m.group(1) or m.group(2), tool))
        elif "Async agent launched" in text and (m := _AGENT.search(text)):
            s.launched.append(("helper", m.group(1), tool))


def scan_helper(lines) -> Scan:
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
