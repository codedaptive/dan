import os
from pathlib import Path

from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.always_turn import always_turn
from dan.buildq.slot.held_ticket import held_ticket
from dan.buildq.slot.is_slot_wrapper import is_slot_wrapper
from dan.buildq.slot.real_tool import real_tool
from dan.model.errors import ToolNotFound


def always_command(ports, deadline: float | None, argv: list[str]) -> list[str]:
    """The exec arguments of `codeteam-slot --always`: the real tool at once under a verified live ticket, else
    run_tool.py with the job file of a ticket taken for it."""
    name, args = argv[0], argv[1:]
    tool = _resolve(ports, name)
    if held_ticket(ports):
        return [tool, *args]
    jf = always_turn(ports, name, args, binary=tool, deadline=deadline)
    ports.env["CODETEAM_SLOT_HELD"] = "1"
    ports.env["CODETEAM_SLOT_TICKET"] = jf.stem
    return [ports.python, str(ports.root / "bin" / "buildq" / "slot" / "run_tool.py"), str(jf), tool, *args]


def _resolve(ports, name: str) -> str:
    if os.path.isabs(name):
        if ports.files.executable(Path(name)) and not is_slot_wrapper(ports, Path(name)):
            return name
        raise AlwaysRefused(2, f"--always: {name} is not an executable outside codeteam-slot wrappers")
    path = os.pathsep.join([ports.env.get("PATH", ""), str(ports.home / ".local" / "bin")])
    try:
        return real_tool(ports, name, {**ports.env, "PATH": path})
    except ToolNotFound as error:
        raise AlwaysRefused(2, f"--always: no real {name} on PATH or in ~/.local/bin outside codeteam-slot "
                               "wrappers") from error
