"""Queue an immediate compaction or a scripted idle refresh."""
from dan.model.mail import RUNTIME
from dan.paths.new_stored_names import NEW_STORED

from .command_roots import command_roots
from .constants import COMPACT_COMMAND, RESUME_LINE
from .missing_commands import missing_commands


def _commands(store, s, cmds):
    return [store.add("runtime", NEW_STORED.sender, RUNTIME, s.display, s.key, c) for c in cmds]


def queue_compaction(store, s, now):
    """Track both commands through the end of the resume turn. Neither is looked up in the seat's command roots."""
    return {"refresh_mids": _commands(store, s, (COMPACT_COMMAND, RESUME_LINE)), "refreshed_at": now}


def queue_refresh(rt, s, st, cmds, now, ctx, why, *, track=False) -> bool:
    """Queue cmds for session s as runtime commands (the loop types them one per turn), record refreshed_at and
    refresh_ctx, and log one line:
    `<display>: <why> (<command names>)`. Only when every command has a file the session can see:
    <root>/commands/<name>.md or <root>/skills/<name>/SKILL.md under one of its command_roots (/compact and
    /clear are built in). Otherwise nothing is queued, the missing names are logged when the missing list
    changes, not every call, and it is False; queuing clears that record. With track (compact mode's refreshes
    only), it also records refresh_mids, the queued messages' ids, which refresh_in_progress reads to hold mail and
    compact-now behind the refresh; clear mode's refreshes record none."""
    missing = missing_commands(rt.files, cmds, command_roots(rt, s))
    rec = st.setdefault(s.key, {})
    if missing:
        if rec.get("refresh_missing") != missing:
            rec["refresh_missing"] = missing
            rt.log(f"{s.display}: refresh not queued; missing command(s): " + ", ".join(f"/{n}" for n in missing))
        return False
    mids = _commands(rt.store, s, cmds)
    rec.update({"refreshed_at": now, "refresh_ctx": ctx})
    if track:
        rec["refresh_mids"] = mids
    rec.pop("refresh_missing", None)
    rt.log(f"{s.display}: {why} ({', '.join(c.split()[0] for c in cmds)})")
    return True
