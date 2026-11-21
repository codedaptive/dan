host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def newest_activity(path):
    """Seconds since the agent OR any of its sibling sub-agents last wrote.

    A parked agent's own transcript is silent while its sub-agents work, so
    judging liveness on its file alone would call a busy wave stalled.
    Sub-agent transcripts land in the same subagents/ directory.
    """
    try:
        return min(host.time.time() - f.stat().st_mtime
                   for f in path.parent.glob("agent-*.jsonl"))
    except Exception:
        return host.time.time() - path.stat().st_mtime
