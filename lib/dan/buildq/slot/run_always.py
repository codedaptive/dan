from __future__ import annotations

import math
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.process_table import process_table
from dan.buildq.queue import Queue
from dan.buildq.slot.admission import wait_for_turn
from dan.buildq.slot.client import real_tool
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.is_slot_wrapper import is_slot_wrapper
from dan.buildq.slot.record_exit import record_exit
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.slot.slot_fault import SlotFault
from dan.model.errors import ToolNotFound
from dan.paths.held_ticket import held_ticket
from dan.paths.queue import queue_path
from dan.paths.ticket_env import TicketEnv


def _parse(args: list[str]) -> tuple[float | None, list[str]]:
    deadline = None
    if args and args[0] == SlotAlways.DEADLINE_FLAG:
        try:
            _, value, *args = args
            deadline = float(value)
        except ValueError as error:
            raise SlotFault(SlotAlways.REFUSED, "expected deadline in seconds") from error
        if not math.isfinite(deadline) or deadline <= 0:
            raise SlotFault(SlotAlways.REFUSED, "deadline must be positive and finite")
    if not args or args[0] != "--" or not args[1:] or not args[1]:
        raise SlotFault(SlotAlways.REFUSED, "expected -- COMMAND [ARG ...]")
    return deadline, args[1:]


def _resolve(ports: SlotPorts, name: str) -> str:
    path = Path(name)
    if path.name in SlotAlways.GATED:
        raise SlotFault(SlotAlways.REFUSED, f"use the gated form for {path.name}")
    if path.is_absolute():
        if not ports.files.exists(path) or not ports.files.executable(path):
            raise SlotFault(SlotAlways.REFUSED, f"not an executable: {name}")
        return name
    if "/" in name:
        raise SlotFault(SlotAlways.REFUSED, f"expected an absolute path or bare name: {name}")
    return _bare_tool(ports, name)


def _bare_tool(ports: SlotPorts, name: str) -> str:
    try:
        return real_tool(ports, name)
    except ToolNotFound as error:
        local = ports.home / ".local" / "bin" / name
        if ports.files.exists(local) and ports.files.executable(local) and not is_slot_wrapper(ports.files, local):
            return str(local)
        raise SlotFault(SlotAlways.REFUSED, str(error)) from error


def run_always(ports: SlotPorts, signals: ForwardSignals, args: list[str]) -> int:
    try:
        deadline, argv = _parse(args)
        tool = _resolve(ports, argv[0])
        q = queue_path(ports.env, ports.expand, lambda: ports.root)
        job = held_ticket(ports.env, q, ports.files, ports.proc, ports.pid, lambda: process_table(ports.proc))
        if job and not job.get("fallback"):
            ticket = ports.env.get(TicketEnv.TICKET) or ports.env[TicketEnv.RUNNER_TICKET]
            ports.env[TicketEnv.TICKET] = ticket
            ports.env[TicketEnv.HELD] = "1"
            return run_tool(ports, signals, tool, argv[1:])
        signals.between()
        jf = wait_for_turn(ports, argv[0], argv[1:], binary=tool, always=True, deadline=deadline)
    except SlotFault as error:
        ports.report(error.line())
        return error.code
    ports.env[TicketEnv.TICKET] = jf.stem
    ports.env[TicketEnv.HELD] = "1"
    code = run_tool(ports, signals, tool, argv[1:])
    if record_exit(ports, jf, code) is False:
        job = Queue(ports, q).read(jf.stem) or {}
        why = (f"ARGV started and was stopped by the queue (job {job.get('state', 'missing')}); "
               "a retry is not known to be safe")
        ports.report(SlotFault(SlotAlways.QUEUE_FAULT, why).line())
        return SlotAlways.QUEUE_FAULT
    return code
