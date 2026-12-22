from __future__ import annotations

from pathlib import Path

from dan.ports.landing import LandingPorts

CCTING_DB = "tessera.db"


def index_tool(
    ports: LandingPorts, folder: Path, *, ting_folder: bool = False
) -> tuple[str | None, str | None, str | None]:
    index = folder / ".codegraph"
    ccting = ports.files.exists(index / CCTING_DB) or (
        ting_folder and ports.files.exists(folder / ".ccting" / "ccting.db")
    )
    if ccting and ports.which(ports.ting):
        return ports.ting, "ccting", None
    codegraph = ports.files.exists(index / "codegraph.db")
    if codegraph and ports.which(ports.graph):
        return ports.graph, "codegraph", None
    if ccting:
        return None, None, "ccting not installed"
    if codegraph:
        return None, None, "codegraph not installed"
    return None, None, f"no ccting or CodeGraph index in {folder}"
