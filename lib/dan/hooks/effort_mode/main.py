import json

from dan.paths.env_name import env_name


def main(stdin, session):
    d = json.load(stdin)
    ev = d.get("hook_event_name"); sid = d.get("session_id", "x"); role = d.get("agent_type") or ""
    if ev not in ("SessionStart", "UserPromptSubmit", "Stop") or not role:
        return 0
    ctx = session()
    from dan.hooks.effort_mode.family import family
    from dan.hooks.effort_mode.ladders import ladders
    from dan.hooks.effort_mode.model_from_transcript import model_from_transcript
    from dan.hooks.effort_mode.rung import rung
    from dan.hooks.effort_mode.text_for import text_for

    L = ladders(ctx)
    if not L or role not in L:
        return 0
    ctx.ports.files.ensure_folder(ctx.STATE); sf = ctx.STATE / f"{sid}.json"
    st = json.loads(ctx.ports.files.read_text(sf)) if ctx.ports.files.exists(sf) else {}
    if ev == "SessionStart":
        level = ctx.env.get(env_name("CODETEAM_EFFORT"), ""); fam = family(d.get("model") or ctx.env.get(env_name("CODETEAM_MODEL")))
        r = rung(L, role, fam, level)
        if not r: return 0
        ctx.ports.files.write(sf, json.dumps({"level": level, "family": fam, "mode": r["mode"]}))
        ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text_for(level, r)}}))
    elif ev == "UserPromptSubmit":
        if st.get("mode"):
            ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                  "additionalContext": f"Current mode: {st['mode']} (effort {st['level']}). End your turn with [Mode: {st['mode']}]."}}))
    elif ev == "Stop":
        level = ((d.get("effort") or {}).get("level") or ctx.env.get("CLAUDE_EFFORT") or "").lower()
        fam = family(model_from_transcript(ctx, d.get("transcript_path", "")) or ctx.env.get(env_name("CODETEAM_MODEL"))) or st.get("family", "")
        if not level or (level == st.get("level") and fam == st.get("family")):
            return 0
        r = rung(L, role, fam, level)
        if not r:
            ctx.ports.files.write(sf, json.dumps({"level": level, "family": fam, "mode": ""})); return 0
        ctx.ports.files.write(sf, json.dumps({"level": level, "family": fam, "mode": r["mode"]}))
        if d.get("stop_hook_active"):
            return 0
        ctx.output(json.dumps({"decision": "block", "reason": text_for(level, r) + "\nAcknowledge the new mode in one line, then end your turn."}))
    return 0
