"""The work orders a live land names, for the patrol's checks that leave them alone."""
from __future__ import annotations

import errno
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from dan.model.errors import ProcessError
from dan.timefmt.stamp import Stamp, stamp

from .running_lands import PS_TIMEOUT_S, running_lands

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolTeam

PS_BACKOFF_S = 3600
_SURVIVOR = re.compile(r"child (\d+) survived SIGKILL")


def _lands(files, land: Path) -> bool:
    """Whether land/wo is a folder. An error other than a missing path is raised: the answer is unknown."""
    try:
        return files.info(land / "wo").is_dir
    except OSError as e:
        if e.errno in (errno.ENOENT, errno.ENOTDIR):
            return False
        raise


def _hold(ports, meta: dict[str, Any], record: Callable[[dict[str, Any]], None]) -> str | None:
    """Why no ps may start now, or None. Forgets an earlier ps that has ended."""
    pid = meta.get("ps_pid")
    if pid is not None:
        if ports.proc.pid_alive(pid, started=meta.get("ps_pid_at")):
            return f"earlier ps pid {pid} still alive (outlived its {PS_TIMEOUT_S} s timeout)"
        record({"ps_pid": None})
    until = meta.get("ps_backoff_until") or 0
    if ports.clock.now() < until:
        return f"back-off until {stamp(until, Stamp.MINUTE)} after a ps timeout of {PS_TIMEOUT_S} s"
    return None


def _ps_error(error: ProcessError, now: float, record: Callable[[dict[str, Any]], None]) -> str:
    """Why ps gave no listing."""
    fields: dict[str, Any] = {}
    survivor = _SURVIVOR.search(str(error))
    if survivor:
        fields = {"ps_pid": int(survivor[1]), "ps_pid_at": now}
    if error.timeout is not None:
        fields |= {"ps_backoff_until": now + PS_BACKOFF_S, "ps_pid_at": now}
    if fields:
        record(fields)
    if error.timeout is None:
        return f"ps failed: {error}"
    return f"ps timed out after {PS_TIMEOUT_S} s"


def patrol_landing(ports, t: PatrolTeam, manifest: str | os.PathLike[str], meta: dict[str, Any] | None = None,
                   save: Callable[[dict[str, Any]], None] | None = None,
                   log: Callable[[str], None] | None = None) -> frozenset[str] | None:
    """running_lands' names on a team with land/wo, frozenset() on any other, or None when they are unknown (the
    reason goes to log). After a timeout no ps starts for PS_BACKOFF_S, nor while a ps that outlived its kill is alive.
    meta: the patrol's state, which keeps both; save(fields) persists the fields changed in it."""
    meta = {} if meta is None else meta

    def record(fields: dict[str, Any]) -> None:
        meta.update(fields)
        if save:
            try:
                save(fields)
            except Exception as e:
                if log:
                    log(f"patrol: landing state not saved ({', '.join(fields)}): {e}")

    try:
        if not _lands(ports.files, t.root / "land"):
            return frozenset()
        reason = _hold(ports, meta, record)
        if reason is None:
            return running_lands(ports.proc, manifest)
    except ProcessError as e:
        reason = _ps_error(e, ports.clock.now(), record)
    except Exception as e:
        reason = f"{type(e).__name__}: {e}"
    if log:
        log(f"patrol: landing list unknown ({reason})")
    return None
