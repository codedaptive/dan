from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

from dan.landing.checks.proof import gate, result_ids
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.restore_zone_folder import restore_zone_folder
from dan.landing.folders.validation import plain_zit_run, zone_run_tip
from dan.landing.folders.zone_push import land_zone
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.shared.commands import GATE, REFUSED, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    require_landing(ports, "zit", team)
    folder = existing_zone_folder(ports, team, "zit", a.zone)
    record = ports.zone_set(team, a.zone)
    partners = [member["zone"] for member in record["members"] if member["zone"] != a.zone] if record else []
    owed: dict[Callable[[LandingPorts, Path], None], JjError | None] = {_refresh_back: None} if partners else {}
    passed = False
    fault = None
    tip = ""
    try:
        with jj_failures(ports, f"zit {a.zone}"):
            lock, merged = _folder_lock(ports, team, folder, a.zone, partners)
            with lock:
                tip = _zone_tip(ports, team, a.zone)
                passed = _gate(ports, team, folder, a.zone, merged, owed)
    finally:
        fault = restore_zone_folder(ports, team, folder, a.zone, owed)
        if fault is not None and not passed:
            print(f"zit {a.zone}: {fault}", file=sys.stderr)
    if not passed:
        print(f"zit {a.zone}: FAIL")
        sys.exit(GATE)
    _finish_pass(ports, team, a.zone, tip, merged[0], fault)


def _finish_pass(ports: LandingPorts, team: Team, zone: str, tip: str, merge: str | None, fault: str | None) -> None:
    """Land a passing run, also when its folder could not be restored, then report that fault (REFUSED, or
    NOT_LANDED when the landing failed too)."""
    if fault is None:
        print(f"zit {zone}: PASS")
    with jj_failures(ports, f"zit {zone}"):
        code = _land(ports, team, zone, tip, merge)
    if fault is not None:
        print(f"zit {zone}: REFUSED: {fault}")
        code = code or REFUSED
    if code:
        sys.exit(code)


def _zone_tip(ports: LandingPorts, team: Team, zone: str) -> str:
    """The zone branch's commit, or "" when the repository has no such branch."""
    return ports.git_history.verified_commit(str(team.repo), f"refs/heads/zone/{zone}")


def _land(ports: LandingPorts, team: Team, zone: str, tip: str, merge: str | None) -> int:
    if merge:
        print(f"zit {zone}: a set run lands no zone commit", file=sys.stderr)
        return 0
    if _zone_tip(ports, team, zone) != tip:
        print(f"zit {zone}: the zone moved during the run; it lands on the next pass")
        return 0
    return land_zone(ports, team, zone, tip) if tip else 0


def _folder_lock(ports: LandingPorts, team: Team, folder: Path, zone: str, partners: list[str]) -> tuple:
    key = f"zone/{zone}"

    def attempt() -> tuple:
        with ExitStack() as stack:
            stack.enter_context(ports.history.zit_lock(team.repo, key))
            merged = (None, ())
            if partners:
                merged = ports.history.refresh_with(folder, partners, wait=False)
            else:
                ports.history.widen_folder(folder, zone_folder_paths(ports, team, zone), wait=False)
            return stack.pop_all(), merged

    return ccwuji_folder_retry(ports, attempt, f"zit {zone}")


def _gate(ports: LandingPorts, team: Team, folder: Path, zone: str, merged: tuple, owed: dict) -> bool:
    merge, tips = merged
    try:
        if jin2(team.m):
            commit = merge or zone_run_tip(ports, folder, zone)
            answer = gate(ports, team, folder, level="zit", timing=("G4", commit, zone))
            passed = answer["exit"] == 0
            row = {"time": now(ports), "zit": f"zone/{zone}", "commit": commit, "result_ids": result_ids(answer)}
            if tips:
                row["with"] = dict(tips)
            team.log(row)
        else:
            passed = plain_zit_run(ports, team, folder, zone, merge)
    finally:
        _settle(ports, owed, _refresh_back, folder)
    return passed


def _settle(ports: LandingPorts, owed: dict, step: Callable[[LandingPorts, Path], object], folder: Path) -> None:
    if step not in owed:
        return
    try:
        step(ports, folder)
        del owed[step]
    except JjError as e:
        owed[step] = e


def _refresh_back(ports: LandingPorts, folder: Path) -> None:
    ports.history.refresh_with(folder, (), wait=False)
