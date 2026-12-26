from dan.buildq.slot.held_prove import held_prove
from dan.buildq.slot.held_record import held_record
from dan.buildq.slot.owner_job_path import owner_job_path
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.write_record import write_record


def held_run(ports, signals, ticket: str, record: str, tool: str, args: list[str], repeat: bool = False) -> int:
    started = ports.clock.now()
    if repeat:
        code = held_prove(ports, signals, tool, args, owner=owner_job_path(ports, ticket))
    else:
        code = run_tool(ports, signals, tool, args)
    write_record(ports, record, held_record(ticket, started, ports.clock.now()), code)
    return code
