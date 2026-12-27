from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack
from functools import partial
from pathlib import Path

from dan.landing.checks.base_reds import base_reds
from dan.landing.checks.proof import failures, gate, result_ids
from dan.landing.checks.proof_cause import proof_cause
from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.checks.zit_reds_at import zit_reds_at
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.partners_at_base import partners_at_base
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.refused_cause import refused_cause
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.landing.folders.set_member import set_member
from dan.landing.folders.unbound_set_refusal import unbound_set_refusal
from dan.landing.folders.unjoined_partner_refusal import unjoined_partner_refusal
from dan.landing.folders.pinned_zit_row import pinned_zit_row
from dan.landing.folders.validation import plain_zit_run, zone_run_tip
from dan.landing.folders.zit_partners import zit_partners
from dan.landing.folders.restore_zone_folder import restore_zone_folder
from dan.landing.folders.zone_push import zone_push
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.shared.commands import GATE, REFUSED, git, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError, ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    require_v55(ports, "zit", team)
    folder = existing_zone_folder(ports, team, "zit", a.zone)
    partners = _partners(ports, team, a.zone)
    owed: dict[Callable[[LandingPorts, Path], None], JjError | None] = {_refresh_back: None} if partners else {}
    try:
        with jj_failures(ports, f"zit {a.zone}"):
            lock, merged = _folder_lock(ports, team, folder, a.zone, partners)
            with lock:
                at_base = merged[0] is None and bool(partners) and partners_at_base(
                    ports, team, partners, zone_run_tip(ports, folder, a.zone))
                cause = _gate(ports, team, folder, a.zone, merged, owed,
                              at_base_partners=partners if at_base else None)
    finally:
        fault = restore_zone_folder(ports, team, folder, a.zone, owed)
    if cause is not None:
        print(f"zit {a.zone}: FAIL: {cause}")
        sys.exit(GATE)
    if fault is not None:
        print(f"zit {a.zone}: REFUSED: {fault}")
        sys.exit(REFUSED)
    print(f"zit {a.zone}: PASS")
    _push_passed(ports, team, folder, a.zone)


def _partners(ports: LandingPorts, team: Team, zone: str) -> list[str]:
    member = set_member(ports, team, zone)
    refusal = unjoined_partner_refusal if member else unbound_set_refusal
    if reason := refusal(ports, team, zone):
        print(f"zit {zone}: REFUSED: {reason}")
        sys.exit(REFUSED)
    partners = zit_partners(ports, team, zone) if member else []
    if member and not partners and ports.zone_set(team, zone) is None:
        if retired := retired_zone_set(ports, team, zone):
            print(f"zit {zone}: retired set {retired['name']}: its requests have closed; zit runs {zone} alone")
    return partners


def _push_passed(ports: LandingPorts, team: Team, folder: Path, zone: str) -> None:
    """Push the zone's own tip when its standalone or combined pass still stands."""
    tip = zone_run_tip(ports, folder, zone)
    row = pinned_zit_row(ports, team, zone, tip)
    if row is not None and (code := zone_push(ports, team, zone, row, tip)):
        sys.exit(code)


def _folder_lock(ports: LandingPorts, team: Team, folder: Path, zone: str, partners: list[str]) -> tuple:
    def attempt() -> tuple:
        with ExitStack() as stack:
            stack.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}"))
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
            cause = _jin_cause(ports, team, folder, zone, commit, answer)
        else:
            cause = _plain_cause(ports, team, folder, zone, merge, at_base_partners)
    finally:
        _settle(ports, owed, _refresh_back, folder)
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


def _jin_cause(ports: LandingPorts, team: Team, folder: Path, zone: str, commit: str, answer: dict) -> str | None:
    if answer["exit"] == 0 and not answer["tests"]:
        cause = selected_nothing_cause(ports, team, folder, zone)
        if cause is None:
            print(f"zit {zone}: no zone integration tests")
        return cause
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
    refused: list[str] = []
    selection_errors: list[str] = []
    if plain_zit_run(ports, team, folder, zone, merge, failed=failed, reds=reds, refused=refused,
                     selection_errors=selection_errors, partners=partners):
        return None
    return selection_errors[0] if selection_errors else refused_cause(refused, failed)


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
