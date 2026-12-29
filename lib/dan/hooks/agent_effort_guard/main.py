import json, time

from dan.hooks.agent_effort_guard.is_claude_agent_tool import is_claude_agent_tool
from dan.hooks.tool_kind import tool_kind

_CODEX_NAMES = {"agent_type": "subagent_type", "task_name": "description", "reasoning_effort": "effort"}


def main(stdin, session):
    try:
        d = json.load(stdin)
    except ValueError:
        return 0
    if tool_kind(d.get("tool_name")) != "agent":
        return 0
    ctx = session()
    is_claude = is_claude_agent_tool(d["tool_name"])
    harness, unreadable = _seat_harness(ctx)
    external = harness in ("agy", "grok")
    if is_claude and external:
        return 0
    if is_claude:
        from dan.hooks.agent_effort_guard.model_refusal import model_refusal

        refusal = model_refusal(ctx, d)
    else:
        refusal = _codex_refusal(ctx, d.get("tool_input") or {})
    if reason := " ".join(filter(None, (refusal, unreadable))):
        if not is_claude:
            print(reason, file=ctx.stderr)
            return 2
        from dan.hooks.agent_effort_guard.deny import deny

        deny(ctx, reason)
    elif not external:
        _drop(ctx, d, {} if is_claude else _CODEX_NAMES)
    return 0


def _seat_harness(ctx):
    from dan.manifest.harness_of import harness_of

    try:
        manifest = ctx.TEAM
        if not manifest:
            if not ctx.MANIFEST and not ctx.ports.files.exists(ctx.manifest):
                return "claude", None
            manifest = ctx.ports.files.read_manifest(ctx.manifest, binary=True)
        return harness_of(manifest, ctx.LANE), None
    except (OSError, RuntimeError, ValueError, AttributeError, KeyError, TypeError) as error:
        return None, f"Refused: seat {ctx.LANE!r}: cannot read its harness from {ctx.manifest}: {error}."


def _codex_refusal(ctx, given):
    model = given.get("model")
    if model in (None, "", "inherit"):
        return None
    from dan.model.route import route

    agent = given.get("agent_type")
    try:
        route("codex", model, role=agent, parent="codex", routing=ctx.TEAM.get("routing"))
    except ValueError as error:
        return f"Refused: {agent or 'the agent'} on codex would run on model {model!r} (from the call's model): {error}."
    return None


def _drop(ctx, d, names):
    try:
        from dan.hooks.agent_effort_guard import bakeoff
    except Exception:
        bakeoff = None
    from dan.hooks.agent_effort_guard.allow import allow
    from dan.hooks.agent_effort_guard.append_row import append_row
    from dan.hooks.agent_effort_guard.start_bakeoff import start_bakeoff

    given = d.get("tool_input") or {}
    inp = {names.get(k, k): v for k, v in given.items()}
    t = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ctx.ports.clock.now()))
    if bakeoff and bakeoff.is_bakeoff(inp):
        start_bakeoff(ctx, bakeoff, inp, d.get("session_id"), t, _without(given, names, "effort"))
        return
    set_keys = [k for k in ("effort", "model") if inp.get(k) not in (None, "")]
    if not set_keys:
        return
    agent = inp.get("subagent_type", "?")
    append_row(ctx, {"t": t, "session": d.get("session_id"), "agent": agent,
                     "set": {k: inp.get(k) for k in set_keys}, "action": "dropped"})
    allow(ctx, f"{agent} started with its own agent file's model and effort; "
          f"the {' and '.join(set_keys)} given was dropped",
          _without(given, names, "effort", "model"))


def _without(given, names, *dropped):
    return {k: v for k, v in given.items() if names.get(k, k) not in dropped}
