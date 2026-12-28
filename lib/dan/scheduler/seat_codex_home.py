from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.team import Session
from dan.paths.codex_home import codex_home
from dan.paths.fault_log import fault_log_path

from .orc_send import orc_send
from .record_seat_fault import record_seat_fault

if TYPE_CHECKING:
    from .runtime import Runtime


def seat_codex_home(rt: Runtime, s: Session, rec: dict, env: Mapping[str, str],
                    expand: Callable[[str], str]) -> Path | None:
    try:
        path = codex_home(env, expand)
    except CodexLaunchRefused as exc:
        if rec.get("codex_home_refused"):
            return None
        home = rt.ports.child_env().get("HOME")
        record_seat_fault(rt.files, rt.clock, fault_log_path(home) if home else None, reason="codex-home-refused",
                          folder=str(s.cwd), log=rt.log, who=s.display,
                          orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt))
        rt.log(f"{s.display}: CODEX_HOME refused ({exc.reason})")
        rec["codex_home_refused"] = exc.reason
        return None
    rec.pop("codex_home_refused", None)
    return path
