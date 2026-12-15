from __future__ import annotations

from dan.runtime.launch import Launch
from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.runtime.registry import Registry

import errno
from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.activity import _lane_process
from dan.runtime.api_resume.settings import (
    LAND_TMP_AGE_HOURS,
    SCRATCH_AGE_HOURS,
)
from dan.runtime.storage import discard
from dan.ports.files import is_file


def newest_mtime(ports: RuntimePorts, path: Path) -> float:
    """Newest modification time in a file or tree, links not followed."""
    newest = ports.files.info(path, follow=False).mtime
    if ports.files.is_dir(path) and not ports.files.is_link(path):
        for root, dirs, files in ports.files.walk(path):
            for f in dirs + files:
                try:
                    newest = max(newest, ports.files.info(Path(root) / f, follow=False).mtime)
                except OSError as error:
                    if error.errno != errno.ENOENT:
                        raise
                    pass
    return newest


def remove_inside(ports: RuntimePorts, base: Path, entry: Path, dry_run: bool) -> bool:
    """Remove `entry` only when it sits inside `base` after resolving the parent;
    a link is removed as a link, never followed."""
    base_r = ports.files.resolve(base)
    if ports.files.resolve(entry.parent) != base_r:
        return False
    if dry_run:
        return True
    if ports.files.is_dir(entry) and not ports.files.is_link(entry):
        discard(ports.files, entry)
    else:
        ports.files.remove(entry, missing_ok=True)
    return True


def sweep_land_tmp(session: Session, t, dry_run: bool):
    """Remove the entries of <worktree_root>/land/tmp untouched for LAND_TMP_AGE_HOURS, lock files excepted."""
    ports = session.ports
    tmp = t.root / "land" / "tmp"
    if not ports.files.is_dir(tmp) or ports.files.is_link(tmp):
        return
    cutoff = ports.clock.now() - LAND_TMP_AGE_HOURS * 3600
    gone = 0
    for entry in ports.files.entries(tmp):
        if entry.name.endswith(".lock"):
            continue
        try:
            if newest_mtime(ports, entry) < cutoff and remove_inside(ports, tmp, entry, dry_run):
                gone += 1
        except OSError as error:
            if error.errno != errno.ENOENT:
                raise
            continue
    if gone:
        Output.say_line(session, f"land/tmp: {'would clear' if dry_run else 'cleared'} {gone} entr{'y' if gone == 1 else 'ies'} "
                 f"untouched for {LAND_TMP_AGE_HOURS} h")


def sweep_scratchpads(session: Session, t, team, dry_run: bool):
    """Empty scratchpads: all of it for a session that is asleep; for a running
    one, only entries untouched for SCRATCH_AGE_HOURS hours."""
    ports = session.ports
    reg = Records.load_json(session, Registry.registry_file(t), {})
    sessions = Records.load_json(session, t.sessions_file, {})
    cutoff = ports.clock.now() - SCRATCH_AGE_HOURS * 3600
    for n in [*team["lanes"], *t.assistants]:
        pad = t.scratchpad(n)
        if not ports.files.is_dir(pad) or ports.files.is_link(pad):
            continue
        # Asleep only when the registry says so and no process of the session runs: a
        # launch whose pid was never recorded is live (2026-10-21: nine lanes at
        # "launching" had their temp folders emptied under them).
        e = reg.get(n, {})
        sid = sessions.get(n, {}).get("id", "")
        asleep = (e.get("state") == "asleep" and not Registry._rt(session).alive(e.get("pid"))
                  and not (sid and Launch.session_live(session, sid)) and not _lane_process(ports, t, n))
        gone = 0
        for entry in ports.files.entries(pad):
            try:
                if (asleep or newest_mtime(ports, entry) < cutoff) and remove_inside(ports, pad, entry, dry_run):
                    gone += 1
            except OSError as error:
                if error.errno != errno.ENOENT:
                    raise
                continue
        if gone:
            Output.say_line(session, f"{n}: scratchpad {'would clear' if dry_run else 'cleared'} {gone} entr{'y' if gone == 1 else 'ies'}")


def sweep_orphan_worktrees(session: Session, t, team, dry_run: bool):
    """Remove folders in a lane's directory that were worktrees git has already
    unregistered: a .git file whose gitdir no longer exists."""
    ports = session.ports
    for n in team["lanes"]:
        d = t.lane_dir(n)
        if not ports.files.is_dir(d):
            continue
        for entry in ports.files.entries(d):
            g = entry / ".git"
            if ports.files.is_link(entry) or not ports.files.is_dir(entry) or not is_file(ports.files, g):
                continue
            line = ports.files.read_text(g).strip()
            if not line.startswith("gitdir:"):
                continue
            if ports.files.exists(Path(line.split(':', 1)[1].strip())):
                continue
            if remove_inside(ports, d, entry, dry_run):
                Output.say_line(session, f"{n}: {'would remove' if dry_run else 'removed'} unregistered worktree folder {entry.name}")
