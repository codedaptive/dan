#!/usr/bin/env python3
"""PreToolUse hook on Agent|Task (roster v3).

A parent may not set `effort` or `model` when it starts a subagent: the agent file sets both,
from roster.md (direct mode) or the proxy alias (alias mode). The hook drops the fields and lets
the call through (updatedInput) rather than refusing it: a refusal made the lead retry, and auto
mode's classifier read the retry as a way around a block and denied it.

One exception (S-8, R-30): `bakeoff-worker` keeps the model it is given, and an effort of medium,
high or xhigh, so a bake-off can choose both; any other effort is dropped and its model kept.
Every bake-off start is logged, with or without a model or effort.

Each drop and each bake-off start is a row in $CODETEAM_HOME/scratchpad/usage/agent-effort-guard.log,
or under the repo holding this hook when CODETEAM_HOME is unset (read by the analysis).
"""
import json, os, sys, time
from pathlib import Path

try:
    from effort_guard_bakeoff import bakeoff_effort, bakeoff_row, is_bakeoff
except Exception:
    # A broken rule module must never stop an agent start: every agent then gets the plain drop.
    def is_bakeoff(tool_input):
        return False

LOG_SUFFIX = Path("scratchpad/usage/agent-effort-guard.log")


def log_path():
    home = os.environ.get("CODETEAM_HOME")
    return (Path(home) if home else Path(__file__).resolve().parents[2]) / LOG_SUFFIX


def append_row(row):
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass


def allow(reason, updated):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "allow",
        "permissionDecisionReason": reason,
        "updatedInput": updated}}))


def start_bakeoff(inp, session, t):
    append_row(bakeoff_row(inp, session, t))
    if bakeoff_effort(inp) != "dropped":
        return
    model = f"model {inp['model']!r}" if inp.get("model") else "no model given"
    allow(f"{inp['subagent_type']} started with {model}; the effort {inp['effort']!r} was "
          "dropped, as a bake-off may set only medium, high or xhigh",
          {k: v for k, v in inp.items() if k != "effort"})


def main():
    try:
        d = json.load(sys.stdin)
    except ValueError:
        return 0
    if d.get("tool_name") not in ("Agent", "Task"):
        return 0
    inp = d.get("tool_input") or {}
    t = time.strftime("%Y-%m-%dT%H:%M:%S")
    if is_bakeoff(inp):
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


if __name__ == "__main__":
    sys.exit(main())
