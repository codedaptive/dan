import os
from pathlib import Path
from typing import Mapping, Optional

from dan.model.errors import ToolNotFound


def real_tool(ports, name: str, env: Optional[Mapping[str, str]] = None) -> str:
    if env is None:
        env = ports.env
    tool = env.get("ZONE_CCJIN", "")
    if name == "ccjin" and os.path.isabs(tool) and not _is_slot_wrapper(ports, Path(tool)):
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
        if ports.files.executable(p) and not _is_slot_wrapper(ports, p):
            return str(p)
    raise ToolNotFound(f"codeteam-slot: no real {name} on PATH outside codeteam-slot wrappers")


def _is_slot_wrapper(ports, p: Path) -> bool:
    resolved = ports.files.resolve(p)
    if resolved.name == "codeteam-slot":
        return True
    try:
        return b"codeteam-slot" in ports.files.read_bytes(resolved, limit=4096)
    except OSError:
        return False
