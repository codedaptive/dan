"""The model a native seat's first turn ran on, checked against the model it was launched with."""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.errors import ProcessError
from dan.model.harness import Harness
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.ports.files import Files
from dan.team.record_seat_fault import record_seat_fault

from .orc_send import orc_send

if TYPE_CHECKING:
    from .runtime import Runtime

_CREATED = re.compile(r"Created conversation ([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})")
_ECHOED = re.compile(r'Resolving model (\S+)|Print mode: starting \(promptLength=\d+, model="([^"\n]+)"')


def _unreported(log_path: str) -> str | None:
    """The installed agy names no backend model."""
    return None


def native_first_turn(rt: Runtime, s: Session, rec: dict, *,
                      agy_report: Callable[[str], str | None] = _unreported) -> bool:
    """Settle the check `rec` owes and keep the session's resume id. False stops the assignment: the session reported
    another model, or none. Grok passes on any Grok model, agy only on the selected one."""
    check = rec["native_model"]
    evidence = {}
    if check["harness"] == Harness.AGY:
        sid, reported, evidence = _agy_models(rt.files, check["log"], agy_report(check["log"]))
        rec["sid"] = sid or rec.get("sid")
        wrong = [name for name in reported if name != check["model"]]
    else:
        reported = _grok_models(rt, s, check["binary"], rec["sid"])
        wrong = [name for name in reported if name.lower().split("-")[0] != "grok"]
    passed = bool(reported) and not wrong
    rec["native_model"] = {**check, **(evidence if passed else {}), "passed": passed}
    if not passed:
        found = f"reported {', '.join(wrong)}" if wrong else "no model reported"
        _fault(rt, s, f"{check['harness']}-model-check: {found}; selected {check['model']}; assignment stopped")
    return passed


def _agy_models(files: Files, log: str, answered: str | None) -> tuple[str | None, list[str], dict[str, str]]:
    try:
        text = files.read_text(Path(log))
    except (OSError, ValueError):
        text = ""
    created = _CREATED.search(text)
    sid = created[1] if created else None
    if answered:
        return sid, [answered], {}
    echoed = list(dict.fromkeys(resolved or printed for resolved, printed in _ECHOED.findall(text)))
    return sid, echoed, {"evidence_kind": "selection-echo"} if echoed else {}


def _grok_models(rt: Runtime, s: Session, binary: str, sid: str) -> list[str]:
    """The models `grok usage` lists for the session; empty when it cannot say."""
    try:
        result = rt.ports.proc.run([binary, "usage", sid], cwd=str(s.cwd), timeout=30)
        if result.returncode:
            return []
        return list(json.loads(result.stdout)["session"]["modelUsage"].keys())
    except (OSError, ProcessError, ValueError, KeyError, TypeError, AttributeError):
        return []


def _fault(rt: Runtime, s: Session, reason: str) -> None:
    home = rt.ports.child_env().get("HOME")
    record_seat_fault(
        rt.files, rt.clock, fault_log_path(home) if home else None, reason=reason, folder=str(s.cwd), log=rt.log,
        who=s.display, orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt))
    rt.log(f"{s.display}: {reason}")
