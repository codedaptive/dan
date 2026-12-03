host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

NOTIFIED = host.re.compile(r"<tool-use-id>(.*?)</tool-use-id>")


def _completed(records):
    """The tool_use ids of background commands Claude Code has reported finished: a <task-notification> in a queued
    command attachment's prompt, in a user record's text (the form older Claude Code versions write), or in a
    queue-operation's content."""
    done = set()
    for record in records:
        attachment = record.get("attachment") or {}
        text = (attachment.get("prompt") if attachment.get("type") == "queued_command"
                else host.text_of((record.get("message") or {}).get("content")) if record.get("type") == "user"
                else record.get("content") if record.get("type") == "queue-operation" else None)
        if isinstance(text, str) and "<task-notification>" in text:
            done.update(NOTIFIED.findall(text))
    return done


def still_running(transcript, records, calls, seen):
    """What a helper started that still runs, one line each: each child neither handed back nor dead, and each
    run_in_background command with no completion record. calls is tool_calls' answer for the helper's entries."""
    uses, results = calls
    running = [line for kind, line in (host.child_state(meta, seen) for meta in host.children_of(transcript).values())
               if kind not in ("handed back", "dead")]
    done = _completed(records)
    return running + [host.waits_on(block, results.get(block.get("id")), {}, seen) for _, block in uses
                      if (block.get("input") or {}).get("run_in_background") and block.get("id") not in done]
