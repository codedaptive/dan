from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack
from functools import partial
from pathlib import Path

from dan.landing.checks.base_reds import base_reds
from dan.landing.checks.proof import failures, gate, result_ids
from dan.landing.checks.proof_cause import proof_cause
from dan.landing.checks.zit_reds_at import zit_reds_at
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.partners_at_base import partners_at_base
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.set_member import set_member
from dan.landing.folders.validation import plain_zit_run, zone_run_tip
from dan.landing.folders.zit_partners import zit_partners
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.shared.commands import GATE, git, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError, ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    require_v55(ports, "zit", team)
    folder = existing_zone_folder(ports, team, "zit", a.zone)
    partners = zit_partners(ports, team, a.zone) if set_member(ports, team, a.zone) else []
    owed = {_refresh_back: None} if partners else {}
    try:
        with jj_failures(ports, f"zit {a.zone}"):
            lock, merged = _folder_lock(ports, team, folder, a.zone, partners)
            with lock:
                at_base = merged[0] is None and bool(partners) and partners_at_base(
                    ports, team, partners, zone_run_tip(ports, folder, a.zone))
                cause = _gate(ports, team, folder, a.zone, merged, owed,
                              at_base_partners=partners if at_base else None)
    finally:
        for step, refused in owed.items():
            _after_lock(ports, team, folder, a.zone, step, refused)
    if cause is not None:
        print(f"zit {a.zone}: FAIL: {cause}")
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


def _gate(ports: LandingPorts, team: Team, folder: Path, zone: str, merged: tuple, owed: dict, *,
          at_base_partners: list[str] | None = None) -> str | None:
    merge, tips = merged
    row = {}
    cause = "no landing set merge"
    try:
        if _refresh_back in owed and not at_base_partners:
            if not merge:
                return cause
            row = {"zit": f"zone/{zone}", "commit": merge, "tip": zone_run_tip(ports, folder, zone),
                   "with": dict(tips), "origin": _origin(ports, team)}
        if jin2(team.m):
            commit = merge or zone_run_tip(ports, folder, zone)
            answer = gate(ports, team, folder, level="zit", timing=("G4", commit, zone))
            row.update(zit=f"zone/{zone}", commit=commit, result_ids=result_ids(answer))
            cause = _jin_cause(ports, team, zone, commit, answer)
        else:
            cause = _plain_cause(ports, team, folder, zone, merge, at_base_partners)
    finally:
        _settle(ports, owed, _refresh_back, folder)
        if _refresh_back in owed:
            cause = f"{_NOT_DONE[_refresh_back]}: {owed[_refresh_back]}"
        if row:
            row.setdefault("tip", row["commit"])
            team.log({"time": now(ports), **row, "passed": cause is None})
    return cause


def _origin(ports: LandingPorts, team: Team) -> str | None:
    try:
        result = git(ports, team.repo, "rev-parse", "--verify", team.m.get("base", "main"), check=False)
    except (OSError, ProcessError):
        return None
    return None if result.returncode else result.stdout.strip()


def _jin_cause(ports: LandingPorts, team: Team, zone: str, commit: str, answer: dict) -> str | None:
    failed = failures(answer) if answer["exit"] not in (0, 3) else set()
    if answer["exit"] and (not failed or base_reds(ports, team, failed, key=f"zone-{zone}", commit=commit)):
        return proof_cause(answer)
    return None


def _plain_cause(ports: LandingPorts, team: Team, folder: Path, zone: str, merge: str | None,
                 partners: list[str] | None) -> str | None:
    def reds(ids: set[str], commit: str) -> set[str]:
        return base_reds(ports, team, ids, key=f"zone-{zone}", commit=commit,
                         prove=partial(zit_reds_at, ports, team, zone, ids=ids))

    failed: list[str] = []
    if plain_zit_run(ports, team, folder, zone, merge, failed=failed, reds=reds, partners=partners):
        return None
    message = "zone integration steps did not pass"
    return message + ": " + ", ".join(failed) if failed else message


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
