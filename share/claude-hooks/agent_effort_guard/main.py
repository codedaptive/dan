import json, os, sys, time

from agent_effort_guard import bakeoff_rules
from agent_effort_guard.allow import allow
from agent_effort_guard.append_row import append_row
from agent_effort_guard.deny import deny
from agent_effort_guard.start_bakeoff import start_bakeoff
from restart_refuse.refusal import refusal


def main():
    try:
        d = json.load(sys.stdin)
    except ValueError:
        return 0
    if d.get("tool_name") not in ("Agent", "Task"):
        return 0
    reason = refusal(d, os.environ)
    if reason:
        deny(reason)
        return 0
    inp = d.get("tool_input") or {}
    t = time.strftime("%Y-%m-%dT%H:%M:%S")
    if bakeoff_rules.is_bakeoff(inp):
        start_bakeoff(inp, d.get("session_id"), t)
        return 0
    set_keys = [k for k in ("effort", "model") if inp.get(k) not in (None, "")]
    if not set_keys:
        return 0
    agent = inp.get("subagent_type", "?")
    append_row({"t": t, "session": d.get("session_id"), "agent": agent,
                "set": {k: inp.get(k) for k in set_keys}, "action": "dropped"})
    allow(f"{agent} started with its own agent file's model and effort; "
          f"the {' and '.join(set_keys)} given was dropped",
          {k: v for k, v in inp.items() if k not in ("effort", "model")})
    return 0
