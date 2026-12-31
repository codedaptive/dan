import os
from pathlib import Path

from dan.buildq.slot.always_refused import NOT_STARTED, AlwaysRefused
from dan.buildq.slot.always_turn import always_turn
from dan.buildq.slot.gated import gated
from dan.buildq.slot.held_ticket import held_ticket
from dan.buildq.slot.is_ccjin_prove import is_ccjin_prove
from dan.buildq.slot.is_slot_wrapper import is_slot_wrapper
from dan.buildq.slot.owner_repeats import owner_repeats
from dan.buildq.slot.prepare_jin import NOT_SYNCED, prepare_jin
from dan.buildq.slot.real_tool import real_tool
from dan.buildq.slot.slot_name import SLOT
from dan.model.errors import ToolNotFound
from dan.paths.env_name import env_name


def always_command(ports, deadline: float | None, argv: list[str], *, record: str | None = None) -> list[str]:
    name, args = argv[0], argv[1:]
    if refusal := prepare_jin(ports, name, args):
        code, line = refusal
        raise AlwaysRefused(code, line.removeprefix(f"{SLOT}: ") + (NOT_STARTED if code == NOT_SYNCED else ""))
    tool = _resolve(ports, name)
    slot = ports.root / "bin" / "buildq" / "slot"
    if ticket := held_ticket(ports):
        repeat = is_ccjin_prove(tool, args) and gated("ccjin", args) and not owner_repeats(ports, ticket)
        if record is None:
            return [ports.python, str(slot / "run_tool.py"), "--held-prove", tool, *args] if repeat else [tool, *args]
        flag = ["--repeat"] if repeat else []
        return [ports.python, str(slot / "run_tool.py"), "--held", ticket, record, *flag, tool, *args]
    jf = always_turn(ports, name, args, binary=tool, deadline=deadline)
    ports.env[env_name("CODETEAM_SLOT_HELD")] = "1"
    ports.env[env_name("CODETEAM_SLOT_TICKET")] = jf.stem
    flag = [] if record is None else ["--record", record]
    return [ports.python, str(slot / "run_tool.py"), str(jf), *flag, tool, *args]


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
