from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

from dan.landing.checks.proof import gate, result_ids
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.validation import plain_zit_run, zone_run_tip
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.shared.commands import GATE, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    require_v55(ports, "zit", team)
    folder = existing_zone_folder(ports, team, "zit", a.zone)
    record = ports.zone_set(team, a.zone)
    partners = [member["zone"] for member in record["members"] if member["zone"] != a.zone] if record else []
    owed = {_refresh_back: None} if partners else {}
    passed = False
    try:
        with jj_failures(ports, f"zit {a.zone}"):
            lock, merged = _folder_lock(ports, team, folder, a.zone, partners)
            with lock:
                passed = _gate(ports, team, folder, a.zone, merged, owed)
    finally:
        for step, refused in owed.items():
            _after_lock(ports, team, folder, a.zone, step, refused)
    if not passed:
        print(f"zit {a.zone}: FAIL")
        sys.exit(GATE)
    print(f"zit {a.zone}: PASS")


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
    if _refresh_back in owed:
        print(f"zit {zone}: zone folder not brought back to its zone; run zit again", file=sys.stderr)
        return False
    return passed


def _settle(ports: LandingPorts, owed: dict, step: Callable[[LandingPorts, Path], object], folder: Path) -> None:
    if step not in owed:
        return
    try:
        step(ports, folder)
        del owed[step]
    except JjError as e:
        owed[step] = e


def _after_lock(ports: LandingPorts, team: Team, folder: Path, zone: str, step: Callable[[LandingPorts, Path], object], refused: Exception | None) -> None:
    """Do step on the folder after the run's ZIT lock is released: refused is its answer under that lock (None when
    the refresh failed and it was not tried). ccwuji_folder_retry judges it first, so a busy refusal on ccwuji's
    folders or op-log lock waits with the ZIT lock released and each further try takes the ZIT lock for its own step
    (SPEC v5.5 §4 step 1, §11 step 1). Best effort: any other failure is one stderr line and the run's result stands,
    since the next zit's refresh resets the folder's paths and tree anyway."""
    pending = [refused] if refused else []

    def attempt() -> None:
        if pending:
            raise pending.pop()
        with ports.history.zit_lock(team.repo, f"zone/{zone}"):
            step(ports, folder)

    try:
        ccwuji_folder_retry(ports, attempt, f"zit {zone}")
    except JjError as e:
        print(f"zit {zone}: {_NOT_DONE[step]}: {e}", file=sys.stderr)


def _refresh_back(ports: LandingPorts, folder: Path) -> None:
    ports.history.refresh_with(folder, (), wait=False)


_NOT_DONE = {_refresh_back: "zone folder not brought back to its zone"}
