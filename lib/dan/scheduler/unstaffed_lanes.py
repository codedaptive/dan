from __future__ import annotations

from typing import TYPE_CHECKING

from dan.failures.append_fault import append_fault
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.team.fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION

from .constants import PROBE_S, START_GIVE_UP
from .wakes import wakes

if TYPE_CHECKING:
    from .runtime import Runtime


def _report(rt: Runtime, key: str, episode: dict) -> None:
    why = episode["why"]
    action = "mail stays queued" if rt.store.pending(key) else "not started"
    rt.log(f"{key}: {action}; {why}")
    home = rt.ports.child_env().get("HOME")
    if not home:
        rt.log(f"{key}: could not record unstaffed fault: HOME is unset")
        return
    detail = "launch folder is missing" if episode["cwd_missing"] else why
    reason = f"{key.encode()[:180].decode(errors='ignore')}: {action}; {detail}"
    try:
        append_fault(rt.files, rt.clock, fault_log_path(home),
                     tool=FAULT_LOG_TOOL, version=FAULT_LOG_VERSION, reason=reason,
                     folder=str(rt.team.dir), minutes_lost=0.0)
    except OSError as exc:
        rt.log(f"{key}: could not record unstaffed fault: {exc}")


def _close(rt: Runtime, key: str, rec: dict) -> None:
    rec["failed_starts"] = 0
    if rec.pop("unstaffed", None):
        rt.log(f"{key}: unstaffed episode over")


def _update_launch(rt: Runtime, session: Session, rec: dict) -> None:
    entry = [session.kind, session.agent, str(session.cwd)]
    missing = not rt.files.exists(session.cwd)
    previous = rec.get("launch")
    rec["launch"] = {"entry": entry, "missing": missing}
    if previous and (previous["entry"] != entry or previous["missing"] and not missing):
        rec["counted_start_at"] = rec.get("starting_at")
        _close(rt, session.key, rec)


def _episode(rt: Runtime, session: Session, rec: dict, now: float) -> dict | None:
    missing = rec["launch"]["missing"]
    failures = rec.get("failed_starts", 0)
    if not missing and failures < START_GIVE_UP:
        if "unstaffed" in rec:
            _close(rt, session.key, rec)
        return None
    if "unstaffed" in rec:
        rec["unstaffed"]["cwd_missing"] = missing
        return rec["unstaffed"]
    episode = {"entry": rec["launch"]["entry"], "cwd_missing": missing, "since": now}
    if missing:
        episode["why"] = f"launch folder {session.cwd} is missing"
    else:
        episode["why"] = f"{failures} starts in a row did not come up"
        episode["probe_at"] = now + PROBE_S
    rec["unstaffed"] = episode
    _report(rt, session.key, episode)
    return episode


def _probe_due(rt: Runtime, key: str, rec: dict, episode: dict, now: float) -> bool:
    if episode["cwd_missing"]:
        return False
    if episode["probe_at"] > now or getattr(rt.team, "held", lambda _k: False)(key):
        return False
    return bool(rec.get("wake_requested")) or any(wakes(m, rec) for m in rt.store.pending(key))


def unstaffed_lanes(rt: Runtime, sessions: dict[str, Session], status: dict, st: dict, now: float) -> set[str]:
    held = set()
    due = []
    for key, session in sessions.items():
        rec = st.setdefault(key, {})
        _update_launch(rt, session, rec)
        if status.get(key) != "absent":
            _close(rt, key, rec)
            continue
        episode = _episode(rt, session, rec, now)
        if not episode:
            continue
        held.add(key)
        if not episode["cwd_missing"] and (rec.get("starting_at") or 0) >= episode["probe_at"]:
            episode["probe_at"] = rec["starting_at"] + PROBE_S
        if _probe_due(rt, key, rec, episode, now):
            due.append((episode["probe_at"], key))
    if due:
        held.remove(min(due)[1])
    return held
