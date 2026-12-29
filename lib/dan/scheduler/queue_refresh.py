"""Queue an immediate compaction or a scripted idle refresh."""
from pathlib import Path

from dan.model.mail import RUNTIME

from .constants import COMPACT_COMMAND, RESUME_LINE
from .missing_commands import missing_commands


def _commands(store, s, cmds):
    return [store.add("runtime", "codeteam", RUNTIME, s.display, s.key, c) for c in cmds]


def _command_file(files, name, cwd):
    roots = (cwd / ".claude", Path(files.expanduser("~", strict=True)) / ".claude")
    return next(path for root in roots
                for path in (root / "commands" / f"{name}.md", root / "skills" / name / "SKILL.md")
                if files.exists(path))


def _codex_commands(rt, s, cmds):
    mids = []
    for cmd in cmds:
        name, _, args = cmd.partition(" ")
        if name == "/compact":
            mids += _commands(rt.store, s, (name, RESUME_LINE))
        elif name not in ("/clear", "/recover-from-compact"):
            body = f"Do the steps of {_command_file(rt.files, name[1:], s.cwd)}"
            if args:
                body += f" with arguments: {args}"
            mids.append(rt.store.add("general", "codeteam", "NOTE", s.display, s.key, body))
    return mids


def queue_compaction(store, s, now, harness=None):
    """Track both commands through the end of the resume turn. Neither needs a slash-command file."""
    codex = (harness or getattr(s, "harness", None)) == "codex"
    compact = "/compact" if codex else COMPACT_COMMAND
    return {"refresh_mids": _commands(store, s, (compact, RESUME_LINE)), "refreshed_at": now}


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
    mids = _codex_commands(rt, s, cmds) if rec.get("harness") == "codex" else _commands(rt.store, s, cmds)
    rec.update({"refreshed_at": now, "refresh_ctx": ctx})
    if track:
        rec["refresh_mids"] = mids
    rec.pop("refresh_missing", None)
    rt.log(f"{s.display}: {why} ({', '.join(c.split()[0] for c in cmds)})")
    return True
