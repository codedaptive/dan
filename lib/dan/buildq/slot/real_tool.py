import os
from pathlib import Path
from typing import Mapping, Optional

from dan.buildq.slot.is_slot_wrapper import is_slot_wrapper
from dan.model.errors import ToolNotFound
from dan.paths.program_name import program_name


def real_tool(ports, name: str, env: Optional[Mapping[str, str]] = None) -> str:
    if env is None:
        env = ports.env
    tool = env.get("ZONE_CCJIN", "")
    if name == "ccjin" and os.path.isabs(tool) and not is_slot_wrapper(ports, Path(tool)):
        return tool
    dirs = env.get("PATH", "").split(os.pathsep)
    if name == "cargo":
        cargo_home = env.get("CARGO_HOME", "")
        dirs += ([str(Path(cargo_home) / "bin")] if cargo_home else []) + [str(ports.home / ".cargo" / "bin")]
    if name == "cctao":
        dirs.append(str(ports.home / ".local" / "bin"))
    for d in dirs:
        if not d or ports.files.resolve(d) == ports.root / "bin":
            continue
        p = Path(d) / name
        if ports.files.executable(p) and not is_slot_wrapper(ports, p):
            return str(p)
    raise ToolNotFound(f"{program_name('codeteam-slot')}: no real {name} on PATH outside codeteam-slot wrappers")
