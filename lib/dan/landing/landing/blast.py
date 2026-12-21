from __future__ import annotations

import json
from pathlib import Path

from dan.landing.folders.index_tool import index_tool
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def landing_blast(
    ports: LandingPorts, team: Team, folder: Path, base: str
) -> tuple[str, tuple[list[str], list[str]] | None]:
    """Return the index label and blast results, or a reason to list changed files instead."""
    tool, label, why = index_tool(ports, folder)
    if tool is None:
        return why, None
    try:
        r = ports.run_tool([tool, "blast", "-b", base, "-f", "json", "--strict", "-p", str(folder)])
        blast = json.loads(r.stdout)
        if label == "ccting" and (blast.get("completeness") or {}).get("complete") is False:
            return f"{label} blast gave no usable answer in {folder}", None
        impacted = blast.get("impacted", [])
        lines = [f"  {seed['name']} ({seed['path']}:{seed['span']})" for seed in blast.get("seeds", [])]
        lines += [
            f"    called by {node['name']} ({node['path']}:{node['span'].split('-')[0].lstrip('L')})"
            for node in impacted
        ]
        return label, (lines, [node["path"] for node in impacted])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return f"{label} blast gave no usable answer in {folder}", None
