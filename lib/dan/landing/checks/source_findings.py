"""source_findings: the findings of a composed set's report that sit on one source's own lines."""

from __future__ import annotations

from pathlib import Path

from dan.landing.checks.composed_own_lines import composed_own_lines
from dan.ports.landing import LandingPorts


def source_findings(ports: LandingPorts, checkout: Path, report: dict, source: dict) -> list[dict]:
    """report's findings, in order, whose path is in source's own diff and whose line (when not null) is one of that
    path's composed lines the source's own diff added or changed."""
    lines: dict[str, set[int]] = {}

    def own(path: str) -> set[int]:
        if path not in lines:
            lines[path] = composed_own_lines(ports, checkout, source["base"], source["commit"], path)
        return lines[path]

    paths = set(source["paths"])
    return [f for f in report["findings"]
            if f["path"] in paths and (f["line"] is None or f["line"] in own(f["path"]))]
