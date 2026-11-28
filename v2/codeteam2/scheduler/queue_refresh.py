"""Runtime commands queued for one idle session, once every one has a file the session can see."""
from ..store import RUNTIME
from .missing_commands import missing_commands


def queue_refresh(rt, s, st, cmds, now, ctx, why) -> bool:
    """Queue cmds for session s as runtime commands (the loop types them one per turn), record refreshed_at and
    refresh_ctx, and log one line: `<display>: <why> (<command names>)`. Only when every command has a file the
    session can see: .claude/commands/<name>.md or .claude/skills/<name>/SKILL.md under its cwd or the home
    folder (/compact and /clear are built in). Otherwise nothing is queued, the missing names are logged when
    the missing list changes, not every call, and it is False; queuing clears that record."""
    missing = missing_commands(cmds, s.cwd)
    rec = st.setdefault(s.key, {})
    if missing:
        if rec.get("refresh_missing") != missing:
            rec["refresh_missing"] = missing
            rt.log(f"{s.display}: refresh not queued; missing command(s): " + ", ".join(f"/{n}" for n in missing))
        return False
    for c in cmds:
        rt.store.add("runtime", "codeteam", RUNTIME, s.display, s.key, c)
    rec.update({"refreshed_at": now, "refresh_ctx": ctx})
    rec.pop("refresh_missing", None)
    rt.log(f"{s.display}: {why} ({', '.join(c.split()[0] for c in cmds)})")
    return True
