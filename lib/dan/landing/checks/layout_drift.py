from argparse import Namespace
from collections.abc import Iterable
from typing import NoReturn

from dan.landing.checks.layout_read import LAYOUT_FILE, read_layout
from dan.landing.checks.layout_reason import layout_reason
from dan.layout.has_place import has_place
from dan.layout.layout_error import LayoutError
from dan.layout.place import place
from dan.model.errors import GitError
from dan.model.layout import Layout
from dan.paths.walls import ORCHESTRATOR
from dan.ports.landing import LandingPorts


def _layout(ports: LandingPorts, repo: str, revision: str) -> Layout | None:
    try:
        return read_layout(ports, repo, revision)
    except LayoutError as error:
        ports.emit(f"layout: {LAYOUT_FILE} at {revision} is not valid: {error}")
        raise SystemExit(1) from error


def _drift(layout: Layout, paths: Iterable[str], prefix: str = "") -> list[str]:
    lines = []
    for path in paths:
        placement = place(layout, path)
        if not placement.inside or placement.output:
            lines.append(f"drift: {prefix}{path}: {layout_reason(layout, path, placement)}")
    return lines


def _entry_drift(layout: Layout, m: dict) -> Iterable[str]:
    groups = [(lane["name"], lane.get("owns", [])) for lane in m.get("lanes", [])]
    groups.append((ORCHESTRATOR, m.get("orchestrator_owns", [])))
    groups.append(("lane_shared", m.get("lane_shared", [])))
    for label, entries in groups:
        for entry in entries:
            stripped = entry.strip("/")
            if not has_place(layout, stripped):
                yield f"drift: {label}: {stripped}: no place in the layout"


def _zone_drift(ports: LandingPorts, team, fallback: Layout) -> list[str]:
    lines = []
    for zone in team.zones:
        folder = team.root / "zwt" / zone
        try:
            if not ports.git_history.inside_worktree(str(folder)):
                continue
        except GitError:
            if not ports.files.is_dir(folder):
                continue
            raise
        layout = _layout(ports, str(folder), "HEAD") or fallback
        lines.extend(_drift(layout, ports.git_index.files(str(folder), untracked=True), f"{zone}: "))
    return lines


def cmd_layout(ports: LandingPorts, team, a: Namespace) -> NoReturn:
    repo = str(team.repo)
    base = team.m.get("base", "main")
    layout = _layout(ports, repo, base)
    if layout is None:
        ports.emit("layout: no layout declared")
        raise SystemExit(0)
    tree = ports.git_history.tree(repo, base)
    lines = _drift(layout, (path for path, entry in tree.items() if entry.kind == "blob"))
    lines.extend(_entry_drift(layout, team.m))
    if a.all:
        lines.extend(_zone_drift(ports, team, layout))
    if not lines:
        ports.emit("layout: no drift")
        raise SystemExit(0)
    for line in lines:
        ports.emit(line)
    raise SystemExit(1)
