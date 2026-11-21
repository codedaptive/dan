host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def handed_back(path):
    """Finished by handing its report back, not by ending a turn. Claude Code 2.1.307 ends a subagent with a
    SubagentHandback tool call, so its transcript's last record is that tool's result and no end_turn ever comes
    (mootx01 lane, 2026-10-29: a reviewer done in 2 minutes was waited on for the full --max). The agent's
    meta.json beside the transcript says "finished": true once Claude Code has closed it."""
    meta = path.with_name(path.name[:-len(".jsonl")] + ".meta.json")
    try:
        return bool(host.json.loads(meta.read_text()).get("finished"))
    except Exception:
        return False
