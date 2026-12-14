"""Runtime commands queued for one idle session, once every one has a file the session can see."""
from dan.model.mail import RUNTIME

from .missing_commands import missing_commands


def queue_refresh(rt, s, st, cmds, now, ctx, why, *, track=False) -> bool:
    """Queue cmds for session s as runtime commands (the loop types them one per turn), record refreshed_at and
    refresh_ctx, and log one line:
    `<display>: <why> (<command names>)`. Only when every command has a file the session can see:
    .claude/commands/<name>.md or .claude/skills/<name>/SKILL.md under its cwd or the home folder (/compact and
    /clear are built in). Otherwise nothing is queued, the missing names are logged when the missing list
    changes, not every call, and it is False; queuing clears that record. With track (compact mode's refreshes
    only), it also records refresh_mids, the queued messages' ids, which refresh_in_progress reads to hold mail and
    compact-now behind the refresh; clear mode's refreshes record none."""
    missing = missing_commands(rt.files, cmds, s.cwd)
    rec = st.setdefault(s.key, {})
    if missing:
        if rec.get("refresh_missing") != missing:
            rec["refresh_missing"] = missing
            rt.log(f"{s.display}: refresh not queued; missing command(s): " + ", ".join(f"/{n}" for n in missing))
        return False
    mids = [rt.store.add("runtime", "codeteam", RUNTIME, s.display, s.key, c) for c in cmds]
    rec.update({"refreshed_at": now, "refresh_ctx": ctx})
    if track:
        rec["refresh_mids"] = mids
    rec.pop("refresh_missing", None)
    rt.log(f"{s.display}: {why} ({', '.join(c.split()[0] for c in cmds)})")
    return True
