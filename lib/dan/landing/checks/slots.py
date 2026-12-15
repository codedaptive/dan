from __future__ import annotations

import os
import re
import shlex
from collections.abc import Iterable
from pathlib import Path

from dan.landing.landing.placement import PLACE
from dan.landing.queue.plan import has_zone_check, make_has_check, zone_check_steps
from dan.landing.shared.commands import run
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def check_slot_command(ports: LandingPorts, team: Team, tree: str | Path) -> str | None:
    """The manifest's [env] ZONE_CHECK_CMD with {root} as the team root, {home} as its team/ folder and ~ expanded
    ("" for a make-only team); None when the team has no check slot: no ZONE_CHECK_CMD and no `check` target in
    tree's Makefile (a `make -n check` probe). It does not read [land] check; the callers decide
    whether the slot runs at all."""
    check_cmd = ports.files.expanduser(
        str(team.m.get("env", {}).get("ZONE_CHECK_CMD", ""))
        .replace("{root}", str(team.root))
        .replace("{home}", str(team.root / "team"))
    )
    dry = run(ports, tree, "make", "-n", "--no-print-directory", "check", check=False)
    if not has_zone_check(check_cmd, make_has_check(dry.returncode, dry.stderr)):
        return None
    return check_cmd


def check_slot_steps(
    ports: LandingPorts, team: Team, tree: str | Path, zones: Iterable[str]
) -> list[tuple[str, str]] | None:
    """One `zone-tool check` step per distinct folder of each zone in zones (zone_check_steps), pinned to the slot's
    command (check_slot_command); None when the team has no check slot."""
    check_cmd = check_slot_command(ports, team, tree)
    if check_cmd is None:
        return None
    return zone_check_steps(team.zones, zones, str(ports.here / "zone-tool"), check_cmd)


def g7_check_step(
    ports: LandingPorts, team: Team, tree: str | Path, zones: Iterable[str]
) -> list[tuple[str, str]] | None:
    """None when the team has no check slot (check_slot_command). The folders are the distinct folders of zones'
    team.zones entries, in zone order; no folder: []. Every step runs `codeteam-land <manifest> g7-check
    <zone>=<folder> ...` (cmd_g7_check) with the slot's command pinned as ZONE_CHECK_CMD. With a slot command: one
    step over every folder, `compile <zone>, ... (<folder>, ...)` naming every zone that holds a folder, one word per
    zone and folder it holds. With an empty one (a make-only team, whose make check takes no folders): a step per
    folder, `compile <zone>, ... (<folder>)` naming the zones holding it, a word for each."""
    check_cmd = check_slot_command(ports, team, tree)
    if check_cmd is None:
        return None
    pairs = list(dict.fromkeys((zone, folder) for zone in zones for folder in team.zones.get(zone, [])))
    groups = (
        [pairs]
        if check_cmd
        else [[pair for pair in pairs if pair[1] == folder] for folder in dict.fromkeys(folder for _, folder in pairs)]
    )
    return [_step(ports, team, check_cmd, group) for group in groups if group]


def _step(ports: LandingPorts, team: Team, check_cmd: str, pairs: list[tuple[str, str]]) -> tuple[str, str]:
    """The labelled g7-check step over pairs' (zone, folder) words."""
    names = ", ".join(dict.fromkeys(zone for zone, _ in pairs))
    label = f"compile {names} ({', '.join(dict.fromkeys(folder for _, folder in pairs))})"
    words = [str(ports.here / "codeteam-land"), str(team.manifest), "g7-check", *(f"{z}={f}" for z, f in pairs)]
    # ZONE_CHECK=1 undoes team_env's ZONE_CHECK=0 for a team check that calls zone-tool check (make zone-check), which
    # skips on 0; the command is pinned so a value inherited from the shell that runs the step cannot select another.
    return label, f"ZONE_CHECK=1 ZONE_CHECK_CMD={shlex.quote(check_cmd)} {shlex.join(words)}"


# A finding's place as compilers and cctao print it: <path>:<line>, maybe followed by :<column>.
# A place line that is itself a warning (`src/a.py:12:3: warning: unused`).
_WARNING_PLACE = PLACE + r"(?::\d+)?:?\s*warning"


def cmd_g7_check(ports: LandingPorts, team: Team, a: object) -> None:
    """Run the check once in the current folder over the distinct folders of a.folders (<zone>=<folder> each), with
    DIR the folder when there is only one, else ".": the pinned ZONE_CHECK_CMD with the folders as its arguments, in
    their order, or, when it is empty (a make-only team), `make --no-print-directory check`. Print its output, then on a
    non-zero exit one line `G7 check: fails in <folder> (<zone>, ...)` per folder an error's <path>:<line> falls in
    (the longest such folder), in a.folders' order, or, when none does, one line saying the failure is the batch's,
    naming every zone. Last, `G7 check: wall time <s> s`. Sends no message: land-verdict fail attributes the errors
    and files any fix-forward. Exits with the check's exit code."""
    zones = {}
    for word in a.folders:
        zone, folder = word.split("=", 1)
        zones.setdefault(os.path.normpath(folder), []).append(zone)
    start = ports.clock.monotonic()
    # Run the command here rather than through `zone-tool check`, which keeps only the last 40 lines: the whole
    # output is kept so every finding can be put on its folder. The empty-command form is zone-tool's own make path.
    cmd = ports.env["ZONE_CHECK_CMD"]
    argv = ["sh", "-c", cmd + ' "$@"', "zone-check", *zones] if cmd else ["make", "--no-print-directory", "check"]
    r = ports.proc.run(
        argv, env=dict(ports.env, DIR=next(iter(zones)) if len(zones) == 1 else "."), capture="merged", stdin=None
    )
    wall = ports.clock.monotonic() - start
    ports.emit(r.text(), end="" if r.text().endswith("\n") or not r.text() else "\n")
    if r.returncode:
        hit = {_holder(path, list(zones)) for path, _ in _error_places(ports, r.text())} - {None}
        failing = [folder for folder in zones if folder in hit]
        for folder in failing:
            ports.emit(f"G7 check: fails in {folder} ({', '.join(zones[folder])})")
        if not failing:
            every = dict.fromkeys(zone for owners in zones.values() for zone in owners)
            ports.emit(f"G7 check: the failure names no reached folder: it is the batch's ({', '.join(every)})")
    ports.emit(f"G7 check: wall time {wall:.1f} s")
    raise SystemExit(r.returncode)


def _holder(path: str, folders: list[str]) -> str | None:
    """The longest of folders that is path itself or one of its parents ("." holds every path), else None."""
    holding = [folder for folder in folders if folder in (".", path) or path.startswith(folder + "/")]
    return max(holding, key=len) if holding else None


def _error_places(ports: LandingPorts, output: str) -> list[tuple[str, str]]:
    """The (path, line) of the <path>:<line> places that belong to errors, the path normalized (relative to the
    current folder when absolute): a line beginning "error" starts an error block and one beginning "warning" a
    warning block; places on an error block's lines count, and a line that itself begins with <path>:<line> (the
    `<path>:<line> Reason:` findings tool-check prints from cctao's report) is a finding of its own and counts,
    unless its text after the place (past an optional :<column> and `:`) begins `warning`: that line ends an error
    block and its places never count."""
    places, in_error = [], False
    for text in output.splitlines():
        warned = re.match(_WARNING_PLACE, text)
        # The warning test comes first: a place line such as `error_util.py:4:1: warning: ...` begins "error" too.
        if warned or text.startswith("warning"):
            in_error = False
        elif text.startswith("error"):
            in_error = True
        if warned or not (in_error or re.match(PLACE, text)):
            continue
        for path, line in re.findall(PLACE, text):
            path = os.path.relpath(path, ports.cwd()) if os.path.isabs(path) else os.path.normpath(path)
            places.append((path, line))
    return places
