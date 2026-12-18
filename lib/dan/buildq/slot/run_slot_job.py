from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import Queue
from dan.buildq.slot.admission import ensure_runner, wait_in_queue
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.record_exit import record_exit
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.wait_for_index import wait_for_index
from dan.buildq.slot.worktree import build_worktree
from dan.model.exit_fields import exit_fields


def run_slot_job(ports: SlotPorts, signals: ForwardSignals, job_file: Path, tool: str, args: list[str]) -> int:
    code = run_tool(ports, signals, tool, args)
    if code == 4 and Path(tool).name == "ccjin":
        q, ticket = job_file.parent, job_file.stem
        queue = Queue(ports, q)
        retry = {"state": "queued", "front": True, "ting_wait": True, "started": None, "position": None, "hold": None}
        try:
            if queue.update(ticket, retry, expect="running", bounded=False) is None:
                return code
        except Exception:
            record_exit(ports, job_file, code)
            return code
        signals.between()
        try:
            wait_for_index(ports, build_worktree(ports) or str(ports.cwd))
            queue.update(ticket, {"ting_wait": False}, expect="queued", bounded=False)
            wait_in_queue(ports, q, job_file, ensure_runner(ports, q))
        except Exception:
            done = {"state": "done", "finished": ports.clock.now(), "position": None, "hold": None,
                    "ting_wait": False, **exit_fields(4, "")}
            try:
                if queue.update(ticket, done, expect="queued", bounded=False) is None:
                    queue.update(ticket, done, expect="running", bounded=False)
            except Exception:
                pass
            return code
        code = run_tool(ports, signals, tool, args)
    record_exit(ports, job_file, code)
    return code
