host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

# Only a startup or a resume begins a new session. A compaction writes a SessionStart record too, but the same
# session goes on, and so do the helpers it started.
STARTS = ("SessionStart:startup", "SessionStart:resume")


def _session_start(session):
    """The timestamp of the session's current start, or None when its transcript records none."""
    starts = [record.get("timestamp") for record in session if record.get("type") == "attachment"
              and (record.get("attachment") or {}).get("hookEvent") == "SessionStart"
              and record["attachment"].get("hookName") in STARTS]
    return starts[-1] if starts else None


def dead_record(transcript, last):
    """The record that shows a helper gone, in a few words, or None; last is its last entry. The caller has found no
    hand-back first: Claude Code sets "finished": true in the meta of a helper that handed back too, so that flag
    alone means dead only for a helper that did not. A restart is the "started again" case; a session that ended with
    no later start leaves no record in its transcript (Claude Code writes no SessionEnd record), so that end is read
    from the loop's records through session_ended: its seat started since under a newer session, or its seat's pane
    closed or absent from herdr on answered reads at least 60 s apart (SPEC-api-retry-wait §4.4)."""
    agent = transcript.name.removesuffix(".jsonl").removeprefix("agent-")
    content = (last.get("message") or {}).get("content")
    if last.get("type") == "user" and host.text_of(content).startswith("[Request interrupted by user"):
        return "interrupted by the user"
    session = host.records_of(transcript.parent.parent.with_suffix(".jsonl"))
    if any(block.get("name") == "TaskStop" and (block.get("input") or {}).get("task_id") == agent
           for _, block in host.tool_calls(session)[0]):
        return "TaskStop by its session"
    meta = transcript.with_name(transcript.name.removesuffix(".jsonl") + ".meta.json")
    if meta.is_file() and host.json.loads(meta.read_text()).get("finished"):
        return "finished: Claude Code closed it without a hand-back"
    start = _session_start(session)
    if start and host.datetime.fromisoformat(last["timestamp"]) < host.datetime.fromisoformat(start):
        return f"session started again at {start}, after its last entry"
    return host.session_ended(transcript.parent.parent.name)
