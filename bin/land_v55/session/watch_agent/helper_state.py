host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

# The records that are entries. Attachments, queue operations, system records and the api-request blobs and shapes
# are written around entries and never count as the last one.
ENTRIES = ("user", "assistant", "api-request")


def _entry_name(record):
    """An entry named by its type and its first block's type: "user tool_result", "assistant text", "api-request"."""
    content = (record.get("message") or {}).get("content")
    if isinstance(content, str):
        return f"{record['type']} text"
    first = next((block.get("type") for block in content or () if isinstance(block, dict)), None)
    return f"{record['type']} {first}" if first else record["type"]


def helper_state(transcript, seen=frozenset()):
    """(kind, what, since) of a helper, read from its transcript and its session's: kind is "handed back",
    "retry wait", "blocked", "quiet" or "dead"; what is what the state rests on or waits on (for "handed back", its
    final message); since is the timestamp of the record the state rests on. Quiet time counts for nothing. seen
    holds the helpers above this one, against a cycle."""
    records = host.records_of(transcript)
    entries = [record for record in records if record.get("type") in ENTRIES]
    if not entries:
        return "quiet", "no entry yet", ""
    last, (uses, results) = entries[-1], host.tool_calls(entries)
    seen = seen | {transcript.name.removesuffix(".jsonl").removeprefix("agent-")}
    handback = next(((record, block) for record, block in uses if block.get("name") == "SubagentHandback"), None)
    if handback:
        return "handed back", str((handback[1].get("input") or {}).get("message", "")), handback[0]["timestamp"]
    ended = last.get("type") == "assistant" and (last.get("message") or {}).get("stop_reason") == "end_turn"
    running = host.still_running(transcript, records, (uses, results), seen) if ended else []
    if ended and not running:
        return "handed back", host.text_of(last["message"].get("content")), last["timestamp"]
    since, named = last["timestamp"], f"last entry {_entry_name(last)} at {last['timestamp']}"
    dead = host.dead_record(transcript, last)
    if dead:
        return "dead", f"{dead}; {named}", since
    open_calls = [(record, block) for record, block in uses if block.get("id") not in results]
    if open_calls:
        record, block = open_calls[-1]
        return "blocked", host.waits_on(block, None, host.children_of(transcript), seen), record["timestamp"]
    if last["type"] == "api-request":
        return "retry wait", f"api-request unanswered: Claude Code's API retry; {named}", since
    if ended:
        return "blocked", "its turn ended while these still run: " + "; ".join(running), since
    return "quiet", named, since
