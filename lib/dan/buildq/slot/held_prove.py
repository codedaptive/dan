from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.buildq.creator_reason import REASON
from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.creator_fault import creator_fault
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.held_ticket import held_ticket
from dan.buildq.slot.is_ccjin_prove import is_ccjin_prove
from dan.buildq.slot.jin_repeats import jin_repeats
from dan.buildq.slot.needs_creator import needs_creator
from dan.buildq.slot.owner_job_path import owner_job_path
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.settle_for_creator import settle_for_creator
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.worktree import build_worktree


def _settle_owner(ports: SlotPorts, owner: Path | None, code: int) -> None:
    ports.report(f"{SLOT}: {REASON}")
    if owner is None and (ticket := held_ticket(ports)):
        owner = owner_job_path(ports, ticket)
    if owner is None:
        creator_fault(ports, fault_folder(ports, None))
    else:
        settle_for_creator(ports, owner, code)


def held_prove(ports: SlotPorts, signals: ForwardSignals, tool: str, args: list[str], log: Path | None = None,
               on_repeat: Callable[[], None] | None = None, repeated: bool = False,
               owner: Path | None = None) -> int:
    code = run_tool(ports, signals, tool, args, log=log)
    if not is_ccjin_prove(tool, args):
        return code
    if "--json" not in args and jin_repeats(code, repeated):
        if on_repeat:
            on_repeat()
        signals.between()
        code = run_tool(ports, signals, tool, args, log=log)
    if code == 5:
        ports.report(f"{SLOT}: Work remains in {build_worktree(ports) or ports.cwd}")
    if needs_creator(ports, code, tool, args):
        _settle_owner(ports, owner, code)
    return code
