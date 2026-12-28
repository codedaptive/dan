from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from dan.manifest.seats import loop_seat_name
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.team import Session
from dan.paths.codex_home import codex_home
from dan.paths.fault_log import fault_log_path
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.team.record_seat_fault import record_seat_fault


def seat_codex_home(files: Files, clock: Clock, rt, home: str | None, s: Session, rec: dict,
                    env: Mapping[str, str], expand: Callable[[str], str]) -> Path | None:
    try:
        path = codex_home(env, expand)
    except CodexLaunchRefused as exc:
        if rec.get("codex_home_refused"):
            return None
        record_seat_fault(
            files, clock, fault_log_path(home) if home else None, reason="codex-home-refused",
            folder=str(s.cwd), log=rt.log, who=s.display,
            orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"),
            send=lambda recipient, body: rt.store.add("general", NEW_STORED.sender, "NOTE", recipient, "orc", body),
        )
        rt.log(f"{s.display}: CODEX_HOME refused ({exc.reason})")
        rec["codex_home_refused"] = exc.reason
        return None
    rec.pop("codex_home_refused", None)
    return path
