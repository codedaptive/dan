from dan.buildq.slot.held_record import held_record
from dan.buildq.slot.run_tool import run_tool
from dan.buildq.slot.write_record import write_record


def held_run(ports, signals, ticket: str, record: str, tool: str, args: list[str]) -> int:
    """Runs the tool on the inherited ticket, writes its --record file and returns the tool's raw code."""
    started = ports.clock.now()
    code = run_tool(ports, signals, tool, args)
    write_record(ports, record, held_record(ticket, started, ports.clock.now()), code)
    return code
