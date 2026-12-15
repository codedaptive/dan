from __future__ import annotations

import json
from pathlib import Path

from dan.landing.interface_changes.callers import CCTING_DB
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def landing_blast(
    ports: LandingPorts, team: Team, folder: Path, base: str
) -> tuple[str, tuple[list[str], list[str]] | None]:
    """blast's lines for G7 and its dependents' files, for the folder against base, with the label of the tool that
    answered: ("ccting", (lines, dependents)) or ("codegraph", (lines, dependents)). ccting answers when the folder
    has ccting's index file (.codegraph/tessera.db, `CCTING_DB`) and the ccting CLI is installed, else codegraph
    when it has a .codegraph/codegraph.db and the codegraph CLI. Without an answer it is (why, None), why being what
    landing_list prints before ": changed files listed instead": no index, the index's CLI not installed, or
    "<label> blast gave no usable answer" when blast fails, a ccting answer's completeness says the index is
    incomplete (complete is false), or the answer is in a shape read here as none. Integration has already moved
    and its position is recorded when this runs, so a bad answer falls back to the changed files rather than
    raising."""
    tool, label, why = _pick(ports, folder)
    if tool is None:
        return why, None
    try:
        r = ports.run_tool([tool, "blast", "-b", base, "-f", "json", "--strict", "-p", str(folder)])
        blast = json.loads(r.stdout)
        if label == "ccting" and (blast.get("completeness") or {}).get("complete") is False:
            return f"{label} blast gave no usable answer in {folder}", None
        impacted = blast.get("impacted", [])
        lines = [f"  {seed['name']} ({seed['path']}:{seed['span']})" for seed in blast.get("seeds", [])]
        # One "called by" line per entry of the one impacted list, printed after all the seeds, not per seed.
        lines += [
            f"    called by {node['name']} ({node['path']}:{node['span'].split('-')[0].lstrip('L')})"
            for node in impacted
        ]
        return label, (lines, [node["path"] for node in impacted])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return f"{label} blast gave no usable answer in {folder}", None


def _pick(ports: LandingPorts, folder: Path) -> tuple[str | None, str | None, str | None]:
    """(tool, label, None) for the CLI that reads folder's index, ccting first, or (None, None, why) without one. The
    label is the literal tool name, never the CLI variable's value, which a test may set to a stand-in path."""
    index = folder / ".codegraph"
    ccting = ports.files.exists(index / CCTING_DB)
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
