import json, time

def main(stdin, session):
    try:
        d = json.load(stdin)
    except ValueError:
        return 0
    if d.get("tool_name") not in ("Agent", "Task"):
        return 0
    ctx = session()
    try:
        from dan.hooks.agent_effort_guard import bakeoff
    except Exception:
        bakeoff = None  # An unavailable rule still permits the plain model/effort drop.
    from dan.hooks.agent_effort_guard.allow import allow
    from dan.hooks.agent_effort_guard.append_row import append_row
    from dan.hooks.agent_effort_guard.deny import deny
    from dan.hooks.agent_effort_guard.model_refusal import model_refusal
    from dan.hooks.agent_effort_guard.start_bakeoff import start_bakeoff
    from dan.hooks.agent_effort_guard.refusal import refusal

    reason = refusal(ctx, d, ctx.env)
    if reason:
        deny(ctx, reason)
        return 0
    reason = model_refusal(ctx, d)
    if reason:
        deny(ctx, reason)
        return 0
    inp = d.get("tool_input") or {}
    t = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ctx.ports.clock.now()))
    if bakeoff and bakeoff.is_bakeoff(inp):
        start_bakeoff(ctx, bakeoff, inp, d.get("session_id"), t)
        return 0
    set_keys = [k for k in ("effort", "model") if inp.get(k) not in (None, "")]
    if not set_keys:
        return 0
    agent = inp.get("subagent_type", "?")
    append_row(ctx, {"t": t, "session": d.get("session_id"), "agent": agent,
                "set": {k: inp.get(k) for k in set_keys}, "action": "dropped"})
    allow(ctx, f"{agent} started with its own agent file's model and effort; "
          f"the {' and '.join(set_keys)} given was dropped",
          {k: v for k, v in inp.items() if k not in ("effort", "model")})
    return 0
