from __future__ import annotations

import sys
from contextlib import ExitStack
from functools import partial
from pathlib import Path

from dan.landing.checks.base_reds import base_reds
from dan.landing.checks.proof import failures, gate, result_ids
from dan.landing.checks.proof_cause import proof_cause
from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.checks.zit_reds_at import zit_reds_at
from dan.landing.folders.feature_inputs import feature_inputs
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.pinned_zit_row import pinned_zit_row
from dan.landing.folders.producer_view import producer_view
from dan.landing.folders.record_feature_results import record_feature_results
from dan.landing.folders.refused_cause import refused_cause
from dan.landing.folders.validation import plain_zit_run, standing_zit_pass, zone_run_tip
from dan.landing.folders.zone_push import zone_push
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.shared.commands import GATE, now
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    require_v55(ports, "zit", team)
    folder = existing_zone_folder(ports, team, "zit", a.zone)
    with jj_failures(ports, f"zit {a.zone}"), _folder_lock(ports, team, folder, a.zone):
        tip = zone_run_tip(ports, folder, a.zone)
        sides, keys = feature_inputs(ports, team, a.zone)
        cause = _gate(ports, team, folder, a.zone, tip, sides)
        if cause is None:
            record_feature_results(ports, a.zone, keys)
    if cause is not None:
        print(f"zit {a.zone}: FAIL: {cause}")
        sys.exit(GATE)
    print(f"zit {a.zone}: PASS")
    _push_passed(ports, team, folder, a.zone)


def _push_passed(ports: LandingPorts, team: Team, folder: Path, zone: str) -> None:
    """Push the zone's own tip when its standalone or combined pass still stands."""
    tip = zone_run_tip(ports, folder, zone)
    row = pinned_zit_row(ports, team, zone, tip)
    if row is not None and (code := zone_push(ports, team, zone, row, tip)):
        sys.exit(code)


def _folder_lock(ports: LandingPorts, team: Team, folder: Path, zone: str) -> ExitStack:
    def attempt() -> ExitStack:
        with ExitStack() as stack:
            stack.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}"))
            ports.history.widen_folder(folder, zone_folder_paths(ports, team, zone), wait=False)
            return stack.pop_all()

    return ccwuji_folder_retry(ports, attempt, f"zit {zone}")


def _gate(ports: LandingPorts, team: Team, folder: Path, zone: str, tip: str, sides: dict[str, str]) -> str | None:
    if not jin2(team.m):
        if sides and standing_zit_pass(ports, team, zone, tip) is not None:
            sides = {}
        with producer_view(ports, team, folder, zone, tip, sides) as tree:
            return _plain_cause(ports, team, tree, zone, tip)
    with producer_view(ports, team, folder, zone, tip, sides) as tree:
        answer = gate(ports, team, tree, level="zit", timing=("G4", tip, zone))
        row = {"zit": f"zone/{zone}", "commit": tip, "tip": tip, "result_ids": result_ids(answer)}
        cause = "zit did not finish"
        try:
            cause = _jin_cause(ports, team, tree, zone, tip, answer)
        finally:
            team.log({"time": now(ports), **row, "passed": cause is None})
    return cause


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


def _plain_cause(ports: LandingPorts, team: Team, folder: Path, zone: str, tip: str) -> str | None:
    def reds(ids: set[str], commit: str) -> set[str]:
        return base_reds(ports, team, ids, key=f"zone-{zone}", commit=commit,
                         prove=partial(zit_reds_at, ports, team, zone, ids=ids))

    failed: list[str] = []
    refused: list[str] = []
    selection_errors: list[str] = []
    if plain_zit_run(ports, team, folder, zone, tip, failed=failed, reds=reds, refused=refused,
                     selection_errors=selection_errors):
        return None
    return selection_errors[0] if selection_errors else refused_cause(refused, failed)
