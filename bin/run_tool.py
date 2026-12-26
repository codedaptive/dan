import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from buildq.slot.wiring import LocalSlot, exit_like_tool, tool_signals
from dan.buildq.slot.run_slot import run_slot


if __name__ == "__main__":
    if sys.argv[1] == "--held-prove":
        from dan.buildq.slot.held_prove import held_prove
        tool, *args = sys.argv[2:]
        ports = LocalSlot(ROOT)
        exit_like_tool(ports, held_prove(ports, tool_signals(ports), tool, args))
    if sys.argv[1] == "--held":
        from dan.buildq.slot.held_run import held_run
        ticket, record, *rest = sys.argv[2:]
        repeat = rest[0] == "--repeat"
        tool, *args = rest[1:] if repeat else rest
        ports = LocalSlot(ROOT)
        exit_like_tool(ports, held_run(ports, tool_signals(ports), ticket, record, tool, args, repeat=repeat))
    job_file, rest = Path(sys.argv[1]), sys.argv[2:]
    watch = rest[0] == "--watch"
    rest = rest[1:] if watch else rest
    record = rest[1] if rest[0] == "--record" else None
    tool, *args = rest if record is None else rest[2:]
    if watch:
        from buildq.wiring import LocalQueue
        from dan.buildq.slot.watch_build import watch_build
        ports = LocalQueue(ROOT)
        code = run_slot(ports, tool_signals(ports), job_file, watch_build, tool, args)
    else:
        from dan.buildq.slot.run_slot_job import run_slot_job
        ports = LocalSlot(ROOT)
        code = run_slot_job(ports, tool_signals(ports), job_file, tool, args)
    if record is not None:
        from dan.buildq.slot.job_record import job_record
        from dan.buildq.slot.write_record import write_record
        write_record(ports, record, job_record(ports, job_file), code)
    exit_like_tool(ports, code)
