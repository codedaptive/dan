from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.admission import wait_for_turn
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.record_exit import record_exit
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.served import Served
from dan.buildq.slot.wait_for_index import wait_for_index
from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import QueueUnavailable


def run_slot_job(ports: SlotPorts, signals: ForwardSignals, job_file: Path, tool: str, args: list[str]) -> int:
    code = run_tool(ports, signals, tool, args)
    record_exit(ports, job_file, code)
    if code != 4 or Path(tool).name != "ccjin":
        return code
    signals.between()
    wait_for_index(ports, build_worktree(ports) or str(ports.cwd))
    try:
        retry = wait_for_turn(ports, "ccjin", args, binary=tool, front=True)
    except Served as error:
        return error.code
    except QueueUnavailable:
        return code
    code = run_tool(ports, signals, tool, args)
    record_exit(ports, retry, code)
    return code
