from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

from dan.landing.checks.proof import gate, result_ids
from dan.landing.features.revision_key import revision_key
from dan.landing.features.zone_producers import zone_producers
from dan.landing.folders.bring_zit_folder_back import bring_zit_folder_back
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.producer_folder import producer_folder
from dan.landing.folders.restore_zone_folder import restore_zone_folder
from dan.landing.folders.set_zit_folder_head import set_zit_folder_head
from dan.landing.folders.validation import plain_zit_run, zone_run_tip
from dan.landing.folders.zone_order_close import ZoneOrderClose
from dan.landing.folders.zone_push import covered_tip, land_zone
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.moves.change_lock import change_lock
from dan.landing.shared.commands import GATE, REFUSED, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    """Test the zone's newest commit, joins going on meanwhile (SPEC v5.5 G3, §6 step 2). A run that ends with the zone
    on another commit is followed at once by a run on that commit; the last run gives the verdict and the landing. A
    folder that could not be brought back to its zone ends the runs."""
    require_landing(ports, "zit", team)
    close = ZoneOrderClose(ports, team, a.zone)
    with close.resume() as covered:
        with jj_failures(ports, f"zit {a.zone}"):
            if covered and covered_tip(close, covered, _zone_tip(ports, team, a.zone)):
                return
        folder = existing_zone_folder(ports, team, "zit", a.zone)
        while True:
            passed, tip, merge, fault = _run(ports, team, folder, a.zone)
            if fault is not None:
                break
            with jj_failures(ports, f"zit {a.zone}"):
                newest = _zone_tip(ports, team, a.zone)
            if (newest != tip or passed) and covered_tip(close, covered, newest):
                return
            if newest == tip:
                break
            print(f"zit {a.zone}: the zone moved to {newest} during the run; the next run starts on it")
        if not passed:
            print(f"zit {a.zone}: FAIL")
            sys.exit(GATE)
        _finish_pass(ports, team, a.zone, tip, merge, fault)


def _run(ports: LandingPorts, team: Team, folder: Path, zone: str) -> tuple[bool, str, str | None, str | None]:
    """One run: its start step, the tests and its end step. Return whether it passed, the zone commit it started on,
    a set run's merge, and why the folder could not be brought back, if it could not. A zone holding feature children
    with producers is tested in a request folder of its own, cut on exactly their sides (producer_folder), and still
    lands its own commit (SPEC v5.5 §17A step 3)."""
    record = ports.zone_set(team, zone)
    partners = [member["zone"] for member in record["members"] if member["zone"] != zone] if record else []
    words = {} if record else zone_producers(ports, team, zone)
    if words:
        revisions = {name: word.partition("@")[2] for name, word in words.items()}
        with jj_failures(ports, f"zit {zone}"), producer_folder(ports, team, zone, [*words.values()]) as (cut, tip):
            return _gate(ports, team, cut, zone, (None, ()), {}, (tip, revisions)), tip, None, None
    owed: dict[Callable[[LandingPorts, Path], None], JjError | None] = {}
    passed = False
    try:
        with jj_failures(ports, f"zit {zone}"):
            lock, merged, tip = _folder_lock(ports, team, folder, zone, partners, owed)
            with lock:
                passed = _gate(ports, team, folder, zone, merged, owed)
    finally:
        fault = restore_zone_folder(ports, team, folder, zone, owed)
        if fault is not None and not passed:
            print(f"zit {zone}: {fault}", file=sys.stderr)
    return passed, tip, merged[0], fault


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
    return land_zone(ports, team, zone, tip, resumed=True) if tip else 0


def _folder_lock(
    ports: LandingPorts, team: Team, folder: Path, zone: str, partners: list[str], owed: dict,
) -> tuple:
    """A run's start step: put the folder on the zone's tip, or on its merge with partners, and detach its HEAD there.
    A folder a killed run left detached is first brought back to its zone. The zone's change lock is held for this step
    only; the ZIT lock is returned held, with the merge and the zone's tip. From the moment the ZIT lock is taken the
    run owes its end step (owed)."""
    def attempt() -> tuple:
        with ExitStack() as stack:
            stack.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}"))
            owed[_refresh_back] = None
            merged = (None, ())
            with change_lock(ports, team, zone):
                if not ports.git_history.current_branch(str(folder)):
                    bring_zit_folder_back(ports, folder, zone, _refresh_back)
                if partners:
                    merged = ports.history.refresh_with(folder, partners, wait=False)
                else:
                    ports.history.widen_folder(folder, zone_folder_paths(ports, team, zone), wait=False)
                set_zit_folder_head(ports, folder, zone, attached=False)
                tip = _zone_tip(ports, team, zone)
            return stack.pop_all(), merged, tip

    return ccwuji_folder_retry(ports, attempt, f"zit {zone}")


def _gate(
    ports: LandingPorts, team: Team, folder: Path, zone: str, merged: tuple, owed: dict,
    feature: tuple[str, dict[str, str]] | None = None,
) -> bool:
    merge, tips = merged
    try:
        if jin2(team.m):
            commit = feature[0] if feature else merge or zone_run_tip(ports, folder)
            answer = gate(ports, team, folder, level="zit", timing=("zone integration tests", commit, zone))
            passed = answer["exit"] == 0
            row = {"time": now(ports), "zit": f"zone/{zone}", "commit": commit, "result_ids": result_ids(answer),
                   "passed": passed, "exit": answer["exit"]}
            if tips:
                row["with"] = dict(tips)
            if feature:
                row["revision"] = revision_key(feature[1])
            team.log(row)
        else:
            passed = plain_zit_run(ports, team, folder, zone, merge, *((feature,) if feature else ()))
    finally:
        _settle(ports, team, folder, zone, owed)
    return passed


def _settle(ports: LandingPorts, team: Team, folder: Path, zone: str, owed: dict) -> None:
    """The run's end step, under the ZIT lock its run holds: HEAD back on the zone's branch, then the folder brought to
    the branch's tip. A refusal stays in owed for restore_zone_folder."""
    if _refresh_back not in owed:
        return
    try:
        with change_lock(ports, team, zone):
            bring_zit_folder_back(ports, folder, zone, _refresh_back)
        del owed[_refresh_back]
    except JjError as e:
        owed[_refresh_back] = e


def _refresh_back(ports: LandingPorts, folder: Path) -> None:
    ports.history.refresh_with(folder, (), wait=False)
