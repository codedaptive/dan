from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.slot.creator_fault import REASON, creator_fault
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.held_ticket import held_ticket
from dan.buildq.slot.jin_repeats import jin_repeats
from dan.buildq.slot.owner_job_path import owner_job_path
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.settle_for_creator import settle_for_creator
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.subcommand import subcommand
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
    if Path(tool).name != "ccjin" or subcommand("ccjin", args) != "prove":
        return code
    if jin_repeats(code, repeated):
        if on_repeat:
            on_repeat()
        signals.between()
        code = run_tool(ports, signals, tool, args, log=log)
    if code == 5:
        ports.report(f"{SLOT}: Work remains in {build_worktree(ports) or ports.cwd}")
    if code == 4 and job_jin(ports, {"env": ports.env}):
        _settle_owner(ports, owner, code)
    return code
