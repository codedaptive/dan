host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

import fcntl
import json
import os
import subprocess
from datetime import datetime, timezone
from types import SimpleNamespace

# The records are SPEC-api-retry-wait §4.4's (Dead); the confirmation is runtime's own: a seat must read absent on
# answered herdr reads this many seconds apart before its session counts as ended (unless the seat has started since
# under a newer session, which needs no read), so one read never ends a session; a read that lists none of the team's
# other seats is not an answered read (_absence).
GRACE_S = 60
# The first answered absence of each session, kept by runtime under the team folder; the loop's files are never written.
# Each judgement (the clock, the herdr read, and the sidecar's read, change and write) runs under an flock on
# <SIDECAR>.lock beside it, so a writer working from a stale read (watch-agents and the patrol judge the same session)
# cannot restore a first absence another has cleared.
SIDECAR = "watch-agent-absent.json"


def _absence(h, seat):
    """What one herdr read says of the seat: "pane closed", "absent from herdr", "" when it is live, or None when herdr
    did not answer (server down or failing, no workspace, or no pane of the team's other seats listed)."""
    from dan.model import errors as herdr
    try:
        if not h.server_running():
            return None
        team = SimpleNamespace(herdr=h, team=SimpleNamespace(product=seat["product"]))
        from dan.scheduler import runtime_workspace  # moved from codeteam2.scheduler in W3c
        ws = runtime_workspace.workspace(team, create=False)
        panes = h.panes(ws) if ws else []
        if not {pane.get("label") for pane in panes} & set(seat["others"]):
            return None
        pane = next((pane for pane in panes if pane.get("label") == seat["label"]), None)
        if pane is None:
            return "pane closed"
        if "agent_status" in pane and "agent" not in pane:
            return "absent from herdr"
        try:
            h.agent_get(pane["pane_id"])
        except herdr.HerdrError as e:
            if e.code != "agent_not_found":
                raise
            return "absent from herdr"
        return ""
    except (subprocess.TimeoutExpired, herdr.HerdrError, OSError):
        return None


def _write(path, firsts):
    # Called with the sidecar's lock held. A temp name per process, as the loop's Team._write_state names its own, so
    # two processes' staged files cannot collide.
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(firsts))
    os.replace(tmp, path)


def session_ended(session_id: str, now: float | None = None) -> str | None:
    """Why the session session_id has ended, read from the loop's records (never a transcript), or None: its seat has
    started since under a newer session (session_id is among the seat's earlier sessions; no herdr read, no grace),
    or its seat's pane closed, or the seat is absent from herdr, on answered reads at least GRACE_S apart. A session
    no team's state records, or a read herdr did not answer, gives None and leaves the kept first absence as it is; a
    live seat clears it."""
    seat = host.seat_of(session_id)
    if seat is None:
        return None
    if seat["newer"]:
        ended = seat["ended_at"]
        at = (f" (at {datetime.fromtimestamp(ended, timezone.utc).isoformat(timespec='seconds')})"
              if isinstance(ended, (int, float)) else "")
        return f"session ended: seat {seat['key']} started since under session {seat['newer']}{at}"
    path = seat["team"] / SIDECAR
    with open(path.with_name(f"{path.name}.lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        now = host.time.time() if now is None else now
        absent = _absence(host.herdr_of(seat["herdr_session"]), seat)
        if absent is None:
            return None
        try:
            firsts = json.loads(path.read_text())
        except (OSError, ValueError):
            firsts = {}
        if not absent:
            if firsts.pop(session_id, None) is not None:
                _write(path, firsts)
            return None
        if session_id not in firsts:
            firsts[session_id] = now
            _write(path, firsts)
        first = firsts[session_id]
    if now - first < GRACE_S:
        return None
    since = datetime.fromtimestamp(first, timezone.utc).isoformat(timespec="seconds")
    where = "'s pane closed" if absent == "pane closed" else " absent from herdr"
    return f"session ended: seat {seat['key']}{where} (on answered herdr reads since {since})"
