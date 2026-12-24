from __future__ import annotations

import os
import re
import shlex
from collections.abc import Iterable, Mapping
from pathlib import Path

from dan.landing.landing.placement import PLACE
from dan.landing.queue.plan import has_zone_check, make_has_check, zone_check_steps
from dan.landing.shared.commands import die, run
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _zone_check_value(ports: LandingPorts, stem: str, env: Mapping) -> str:
    """env's ZONE_CHECK_CMD; refuses (die, exit 5) when env has no such key."""
    if "ZONE_CHECK_CMD" not in env:
        die(
            ports,
            f"G7 check: team {stem} has no env.ZONE_CHECK_CMD in its manifest; add it (empty for a make-only team)",
        )
    return str(env["ZONE_CHECK_CMD"])


def check_slot_command(ports: LandingPorts, team: Team, tree: str | Path) -> str | None:
    """The manifest's [env] ZONE_CHECK_CMD with {root} as the team root, {home} as its team/ folder and ~ expanded
    ("" for a make-only team); refuses (exit 5) when the manifest has no ZONE_CHECK_CMD. None when the value is empty
    and tree's Makefile has no `check` target (a `make -n check` probe). It does not read [land] check."""
    check_cmd = ports.files.expanduser(
        _zone_check_value(ports, team.manifest.stem, team.m.get("env", {}))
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
    """One `zone-tool check` step per distinct folder of each zone in zones, pinned to check_slot_command's command;
    None when it is None."""
    check_cmd = check_slot_command(ports, team, tree)
    if check_cmd is None:
        return None
    return zone_check_steps(team.zones, zones, str(ports.here / "zone-tool"), check_cmd)


def g7_check_step(
    ports: LandingPorts, team: Team, tree: str | Path, zones: Iterable[str]
) -> list[tuple[str, str]] | None:
    """The `codeteam-land <manifest> g7-check <zone>=<folder> ...` steps over the distinct folders of zones'
    team.zones entries, in zone order, with check_slot_command's command pinned as ZONE_CHECK_CMD; None when it is
    None, [] with no folder. A non-empty command: one step over every folder. An empty one: one step per folder."""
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
    return label, f"ZONE_CHECK=1 ZONE_CHECK_CMD={shlex.quote(check_cmd)} {shlex.join(words)}"


# A finding's place as compilers and cctao print it: <path>:<line>, maybe followed by :<column>.
# A place line that is itself a warning (`src/a.py:12:3: warning: unused`).
_WARNING_PLACE = PLACE + r"(?::\d+)?:?\s*warning"


def cmd_g7_check(ports: LandingPorts, team: Team, a: object) -> None:
    """Refuse (exit 5) before running anything when ports.env has no ZONE_CHECK_CMD. Else run the check once in the
    current folder over the distinct folders of a.folders (<zone>=<folder> each), with DIR the folder when there is
    only one, else ".": ZONE_CHECK_CMD with the folders as its arguments, or, when it is empty, `make
    --no-print-directory check`. Print its output, then on a non-zero exit one line `G7 check: fails in <folder>
    (<zone>, ...)` per folder an error's <path>:<line> falls in (the longest such folder), in a.folders' order, or,
    when none does, one line saying the failure is the batch's, naming every zone. Last, `G7 check: wall time <s> s`.
    Exits with the check's exit code."""
    zones = {}
    for word in a.folders:
        zone, folder = word.split("=", 1)
        zones.setdefault(os.path.normpath(folder), []).append(zone)
    cmd = _zone_check_value(ports, team.manifest.stem, ports.env)
    start = ports.clock.monotonic()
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
