from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from .resources import Resources
from dan.ports.files import is_file

# Only a startup or a resume begins a new session. A compaction writes a SessionStart record too, but the same
# session goes on, and so do the helpers it started.
STARTS = ("SessionStart:startup", "SessionStart:resume")


# The records that are entries. Attachments, queue operations, system records and the api-request blobs and shapes
# are written around entries and never count as the last one.
ENTRIES = ("user", "assistant", "api-request")


NOTIFIED = re.compile(r"<tool-use-id>(.*?)</tool-use-id>")


# A build-queue job's ticket as zone-tool prints it: date, time and six hex digits.
TICKET = re.compile(r"\d{8}-\d{6}-[0-9a-f]{6}")


OUTPUT = re.compile(r"Output is being written to: (\S+)")


class Transcript(Resources):
    def child_state(self, meta_path, seen):
        """(kind, line) of one child helper: its state from helper_state on its own transcript, and a line naming its id,
        its description, that state and since when. A child already in seen is a cycle in the meta files: it is not read
        again and counts as quiet, so it is never taken for handed back or dead."""
        meta = json.loads(self.ports.files.read_text(meta_path))
        agent = meta_path.name.removesuffix(".meta.json").removeprefix("agent-")
        if agent in seen:
            kind, what, since = "quiet", "a cycle among the helpers' meta files", ""
        else:
            kind, what, since = self.helper_state(meta_path.with_name(f"agent-{agent}.jsonl"), seen)
        return kind, f"helper {agent} ({meta.get('description', '')}): {kind} since {since}: {what}"

    def children_of(self, transcript):
        """The helpers this helper started: {the Agent call's tool_use id: the child's .meta.json}, for each meta file
        beside the transcript whose parentAgentId is this helper's id."""
        agent = transcript.name.removesuffix(".jsonl").removeprefix("agent-")
        children = {}
        for meta_path in self.ports.files.glob(transcript.parent, "agent-*.meta.json"):
            meta = json.loads(self.ports.files.read_text(meta_path))
            if meta.get("parentAgentId") == agent:
                children[meta.get("toolUseId")] = meta_path
        return children

    @staticmethod
    def _session_start(session):
        """The timestamp of the session's current start, or None when its transcript records none."""
        starts = [
            record.get("timestamp")
            for record in session
            if record.get("type") == "attachment"
            and (record.get("attachment") or {}).get("hookEvent") == "SessionStart"
            and record["attachment"].get("hookName") in STARTS
        ]
        return starts[-1] if starts else None

    def dead_record(self, transcript, last):
        """The record that shows a helper gone, in a few words, or None; last is its last entry. The caller has found no
        hand-back first: Claude Code sets "finished": true in the meta of a helper that handed back too, so that flag
        alone means dead only for a helper that did not. A restart is the "started again" case; a session that ended with
        no later start leaves no record in its transcript (Claude Code writes no SessionEnd record), so that end is read
        from the loop's records through session_ended: its seat started since under a newer session, or its seat's pane
        closed or absent from herdr on answered reads at least 60 s apart (SPEC-api-retry-wait §4.4)."""
        agent = transcript.name.removesuffix(".jsonl").removeprefix("agent-")
        content = (last.get("message") or {}).get("content")
        if last.get("type") == "user" and self.text_of(content).startswith("[Request interrupted by user"):
            return "interrupted by the user"
        session = self.records_of(transcript.parent.parent.with_suffix(".jsonl"))
        if any(
            block.get("name") == "TaskStop" and (block.get("input") or {}).get("task_id") == agent
            for _, block in self.tool_calls(session)[0]
        ):
            return "TaskStop by its session"
        meta = transcript.with_name(transcript.name.removesuffix(".jsonl") + ".meta.json")
        if is_file(self.ports.files, meta) and json.loads(self.ports.files.read_text(meta)).get("finished"):
            return "finished: Claude Code closed it without a hand-back"
        start = self._session_start(session)
        if start and datetime.fromisoformat(last["timestamp"]) < datetime.fromisoformat(start):
            return f"session started again at {start}, after its last entry"
        return self.session_ended(transcript.parent.parent.name)

    @staticmethod
    def _entry_name(record):
        """An entry named by its type and its first block's type: "user tool_result", "assistant text", "api-request"."""
        content = (record.get("message") or {}).get("content")
        if isinstance(content, str):
            return f"{record['type']} text"
        first = next((block.get("type") for block in content or () if isinstance(block, dict)), None)
        return f"{record['type']} {first}" if first else record["type"]

    def helper_state(self, transcript, seen=frozenset()):
        """(kind, what, since) of a helper, read from its transcript and its session's: kind is "handed back",
        "retry wait", "blocked", "quiet" or "dead"; what is what the state rests on or waits on (for "handed back", its
        final message); since is the timestamp of the record the state rests on. Quiet time counts for nothing. seen
        holds the helpers above this one, against a cycle."""
        records = self.records_of(transcript)
        entries = [record for record in records if record.get("type") in ENTRIES]
        if not entries:
            return "quiet", "no entry yet", ""
        last, (uses, results) = entries[-1], self.tool_calls(entries)
        seen = seen | {transcript.name.removesuffix(".jsonl").removeprefix("agent-")}
        handback = next(((record, block) for record, block in uses if block.get("name") == "SubagentHandback"), None)
        if handback:
            return "handed back", str((handback[1].get("input") or {}).get("message", "")), handback[0]["timestamp"]
        ended = last.get("type") == "assistant" and (last.get("message") or {}).get("stop_reason") == "end_turn"
        running = self.still_running(transcript, records, (uses, results), seen) if ended else []
        if ended and not running:
            return "handed back", self.text_of(last["message"].get("content")), last["timestamp"]
        since, named = last["timestamp"], f"last entry {self._entry_name(last)} at {last['timestamp']}"
        dead = self.dead_record(transcript, last)
        if dead:
            return "dead", f"{dead}; {named}", since
        open_calls = [(record, block) for record, block in uses if block.get("id") not in results]
        if open_calls:
            record, block = open_calls[-1]
            return "blocked", self.waits_on(block, None, self.children_of(transcript), seen), record["timestamp"]
        if last["type"] == "api-request":
            return "retry wait", f"api-request unanswered: Claude Code's API retry; {named}", since
        if ended:
            return "blocked", "its turn ended while these still run: " + "; ".join(running), since
        return "quiet", named, since

    def records_of(self, path):
        """Every JSON record of a transcript, in order; [] when there is no transcript. A line that does not parse is
        skipped: the last line may be half written."""
        if not self.ports.files.exists(path):
            return []
        records = []
        for line in self.ports.files.read_text(path, errors="replace").splitlines():
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
        return [record for record in records if isinstance(record, dict)]

    def _completed(self, records):
        """The tool_use ids of background commands Claude Code has reported finished: a <task-notification> in a queued
        command attachment's prompt, in a user record's text (the form older Claude Code versions write), or in a
        queue-operation's content."""
        done = set()
        for record in records:
            attachment = record.get("attachment") or {}
            text = (
                attachment.get("prompt")
                if attachment.get("type") == "queued_command"
                else self.text_of((record.get("message") or {}).get("content"))
                if record.get("type") == "user"
                else record.get("content")
                if record.get("type") == "queue-operation"
                else None
            )
            if isinstance(text, str) and "<task-notification>" in text:
                done.update(NOTIFIED.findall(text))
        return done

    def still_running(self, transcript, records, calls, seen):
        """What a helper started that still runs, one line each: each child neither handed back nor dead, and each
        run_in_background command with no completion record. calls is tool_calls' answer for the helper's entries."""
        uses, results = calls
        running = [
            line
            for kind, line in (self.child_state(meta, seen) for meta in self.children_of(transcript).values())
            if kind not in ("handed back", "dead")
        ]
        done = self._completed(records)
        return running + [
            self.waits_on(block, results.get(block.get("id")), {}, seen)
            for _, block in uses
            if (block.get("input") or {}).get("run_in_background") and block.get("id") not in done
        ]

    @staticmethod
    def text_of(content):
        """The text of a message's or a tool result's content: the string itself, or its text blocks joined."""
        if isinstance(content, str):
            return content
        return " ".join(
            block.get("text", "") for block in content or () if isinstance(block, dict) and block.get("type") == "text"
        )

    @staticmethod
    def _blocks(record):
        content = (record.get("message") or {}).get("content")
        return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []

    def tool_calls(self, entries):
        """The tool calls in a transcript's records as (record, tool_use block), in order, and {tool_use id: its result's
        text}. Each content block is a line of its own, so a call and its result are matched by id across lines."""
        uses = [
            (record, block)
            for record in entries
            if record.get("type") == "assistant"
            for block in self._blocks(record)
            if block.get("type") == "tool_use"
        ]
        results = {
            block.get("tool_use_id"): self.text_of(block.get("content"))
            for record in entries
            if record.get("type") == "user"
            for block in self._blocks(record)
            if block.get("type") == "tool_result"
        }
        return uses, results

    def _output_of(self, result):
        """The text of the output file a background command's result names, or "" when there is none yet."""
        named = OUTPUT.search(result or "")
        path = Path(named.group(1).rstrip(".")) if named else None
        return self.ports.files.read_text(path, errors="replace") if path and is_file(self.ports.files, path) else ""

    def waits_on(self, block, result, children, seen):
        """What one tool call waits on: the child helper it started, named with that child's own state; else its command,
        with the build-queue ticket the command, or the output file its result names, carries."""
        if block.get("id") in children:
            return self.child_state(children[block["id"]], seen)[1]
        inputs = block.get("input") or {}
        command = inputs.get("command") or inputs.get("description") or ""
        ticket = TICKET.search(command) or TICKET.search(self._output_of(result))
        return f"{block.get('name')} `{command}`" + (f", ticket {ticket.group()}" if ticket else "")
