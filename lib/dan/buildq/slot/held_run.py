from dan.buildq.slot.held_prove import held_prove
from dan.buildq.slot.held_record import held_record
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.write_record import write_record
from dan.paths.queue import queue_path


def held_run(ports, signals, ticket: str, record: str, tool: str, args: list[str], repeat: bool = False) -> int:
    started = ports.clock.now()
    if repeat:
        owner = queue_path(ports.env, ports.expand, lambda: ports.root) / f"{ticket}.json"
        code = held_prove(ports, signals, tool, args, owner=owner)
    else:
        code = run_tool(ports, signals, tool, args)
    write_record(ports, record, held_record(ticket, started, ports.clock.now()), code)
    return code
