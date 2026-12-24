import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from buildq.slot.wiring import LocalSlot, exit_like_tool, tool_signals
from dan.buildq.slot.record_exit import record_exit

if __name__ == "__main__":
    job_file, rest = Path(sys.argv[1]), sys.argv[2:]
    watch = rest[0] == "--watch"
    tool, *args = rest[1:] if watch else rest
    if watch:
        from buildq.wiring import LocalQueue
        from dan.buildq.slot.watch_build import watch_build
        ports = LocalQueue(ROOT)
        code = watch_build(ports, tool_signals(ports), tool, args)
        record_exit(ports, job_file, code)
    else:
        from dan.buildq.slot.run_slot_job import run_slot_job
        ports = LocalSlot(ROOT)
        code = run_slot_job(ports, tool_signals(ports), job_file, tool, args)
    exit_like_tool(ports, code)
