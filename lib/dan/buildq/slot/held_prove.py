from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.jin_repeats import jin_repeats
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.subcommand import subcommand
from dan.buildq.slot.worktree import build_worktree


def held_prove(ports: SlotPorts, signals: ForwardSignals, tool: str, args: list[str], log: Path | None = None,
               on_repeat: Callable[[], None] | None = None, repeated: bool = False) -> int:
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
    return code
