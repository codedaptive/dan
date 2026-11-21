import json
import os
import re
import time


def asked_codegraph(d):
    """How many CodeGraph calls (MCP tool or `codegraph` in Bash) the agent made in the tail of its own transcript,
    and the seconds since the last one. Subagents write to <session>/subagents/agent-<agent_id>.jsonl."""
    t = d.get("transcript_path") or ""
    if d.get("agent_id") and t:
        t = os.path.join(t[:-6] if t.endswith(".jsonl") else t, "subagents", f"agent-{d['agent_id']}.jsonl")
    try:
        with open(t, "rb") as fh:
            fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 1048576))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None, None
    count, last = 0, None
    for l in lines:
        if "codegraph" not in l or '"tool_use"' not in l:
            continue
        try:
            r = json.loads(l)
        except ValueError:
            continue
        for b in (r.get("message") or {}).get("content") or []:
            if not isinstance(b, dict) or b.get("type") != "tool_use":
                continue
            if b.get("name", "").startswith("mcp__codegraph") or (
                    b.get("name") == "Bash" and re.search(r"(^|[\s/;&|])codegraph\s", (b.get("input") or {}).get("command", ""))):
                count += 1; last = r.get("timestamp")
    ago = None
    if last:
        try:
            import datetime as _dt
            ago = int(time.time() - _dt.datetime.fromisoformat(last.replace("Z", "+00:00")).timestamp())
        except ValueError:
            pass
    return count, ago
