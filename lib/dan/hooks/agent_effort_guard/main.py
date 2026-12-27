import json, time
from collections.abc import Callable
from io import TextIOBase

from dan.hooks.agent_effort_guard.lead_start_gate import lead_start_gate
from dan.hooks.agent_effort_guard.harness_of import harness_of
from dan.hooks.tool_kind import tool_kind
from dan.model.harness import Harness

_CODEX_NAMES = {"agent_type": "subagent_type", "task_name": "description", "reasoning_effort": "effort"}


def main(stdin: TextIOBase, session: Callable, dirty_folders: Callable | None = None) -> int:
    try:
        d = json.load(stdin)
    except ValueError:
        return 0
    if tool_kind(d.get("tool_name")) != "agent":
        return 0
    given = d.get("tool_input") or {}
    names = {} if harness_of(d["tool_name"]) is Harness.CLAUDE_CODE else _CODEX_NAMES
    inp = {names.get(k, k): v for k, v in given.items()}
    ctx = session()
    if lead_start_gate(ctx, inp, dirty_folders):
        return 0
    return _judge(ctx, d, inp, given, names)


def _set_keys(inp):
    return [k for k in ("effort", "model") if inp.get(k) not in (None, "")]


def _without(given, names, *dropped):
    return {k: v for k, v in given.items() if names.get(k, k) not in dropped}


def _judge(ctx, d, inp, given, names):
    try:
        from dan.hooks.agent_effort_guard import bakeoff
    except Exception:
        bakeoff = None
    from dan.hooks.agent_effort_guard.allow import allow
    from dan.hooks.agent_effort_guard.append_row import append_row
    from dan.hooks.agent_effort_guard.refuse import refuse
    from dan.hooks.agent_effort_guard.resolve_call import resolve_call
    from dan.hooks.agent_effort_guard.start_bakeoff import start_bakeoff

    agent = inp.get("subagent_type", "?")
    if broken := resolve_call(ctx, d["tool_name"], inp):
        return refuse(ctx, broken, agent)
    session_id = d.get("session_id")
    t = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ctx.ports.clock.now()))
    if bakeoff and bakeoff.is_bakeoff(inp):
        start_bakeoff(ctx, bakeoff, inp, session_id, t, _without(given, names, "effort"))
        return 0
    set_keys = _set_keys(inp)
    if not set_keys:
        return 0
    append_row(ctx, {"t": t, "session": session_id, "agent": agent,
                     "set": {k: inp.get(k) for k in set_keys}, "action": "dropped"})
    allow(ctx, f"{agent} started with its own agent file's model and effort; "
          f"the {' and '.join(set_keys)} given was dropped", _without(given, names, "effort", "model"))
    return 0
