from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

from dan.landing.checks.proof import gate, result_ids
from dan.landing.folders.ccjin import ccjin_zit
from dan.landing.folders.cleanup import remove_joined
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.receipts import receipt_files, receipts_file_set
from dan.manifest.reader import runs_ccjin
from dan.landing.folders.validation import plain_zit_run, zone_run_tip
from dan.landing.folders.zones import ccwuji_folder_retry, existing_zone_folder
from dan.landing.shared.commands import GATE, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zit(ports: LandingPorts, team, a):
    """Run the zone's integration tests in its folder on the zone's newest commit, holding the zone's ZIT lock so no
    join moves the zone meanwhile (SPEC v5.5 §6; §5 step 1, G3). A zone in a landing set (zone_set) runs them on a
    merge of its zone's tip with each partner zone's tip, the set's other members in members order (SPEC v5.5 §17,
    step 4 on ccwuji). The ZIT lock is taken for each try of the folder refresh (_folder_lock), released while it waits
    after a call answers busy on ccwuji's folders or op-log lock (SPEC v5.5 §4 step 1), and kept from the successful
    try through the run. The run's own folder calls (refresh, widen_for_run, refresh back, narrow) pass wait False,
    so under WUJI_FOLDERS_WAIT_SECS=0 ccwuji refuses a held folders lock at once (exit 4, busy) and the wait for it,
    or for a held op-log lock, happens in ccwuji_folder_retry with the ZIT lock released; remove_joined's folder
    remove and the receipts commit (_carry) still wait inside their calls (codeteam_ccwuji, wait True) with the ZIT
    lock held.
    After the run, pass, fail or error, still under the run's ZIT lock: a set zone's folder goes back to its zone alone
    (a plain refresh, _refresh_back); then a ccjin team's receipts and G4 row are written (_carry), the receipts
    committed only once the folder is back, since ccwuji refuses commit-files on the merge. A set run whose folder is
    not back under the run's ZIT lock does not stand: no receipts commit, its G4 row has "receipts": null, one stderr
    line says zit must run again, and it exits 3. On a pass that stands, the zone's joined request folders whose
    removal at join failed are removed (remove_joined); then on a ccjin team the folder is narrowed back, so the next
    G4 run cannot widen between this run and the narrow and have its covers taken back (SPEC v5.5 §11 step 1). A
    refresh back or a narrow refused as busy is tried again once the lock is released, each
    try under the ZIT lock again (_after_lock, SPEC v5.5 §4 step 1). A team that runs ccjin (runs_ccjin) runs ccjin
    instead (_run): with --fresh (a.fresh) every check whose last receipt is not proven runs fresh first (SPEC v5.5 §6
    step 2; every check the step names, when `ccjin status` cannot be read); without it, only the checks whose last
    receipt failed, is broken, or is flaky where flaky does not count (§8 step 3 rule 2; none when status cannot be
    read). The run itself is plain `ccjin run`, so a proven receipt answers.
    Exit 0 pass, 3 fail (the FAIL line follows the narrow); 1 for a library failure."""
    require_v55(ports, "zit", team)
    ccjin = not jin2(team.m) and runs_ccjin(team)
    folder = existing_zone_folder(ports, team, "zit", a.zone)
    record = ports.zone_set(team, a.zone)
    partners = [member["zone"] for member in record["members"] if member["zone"] != a.zone] if record else []
    # The steps still owed after the run, in order, each with its refusal under the run's lock (None: not tried).
    owed = {step: None for step, due in ((_refresh_back, partners), (_narrow_folder, ccjin)) if due}
    passed = False
    try:
        # jj_failures outside the lock's retry, so a busy refusal reaches ccwuji_folder_retry first.
        with jj_failures(ports, f"zit {a.zone}"):
            lock, merged = _folder_lock(ports, team, folder, a.zone, ccjin, partners)
            with lock:
                passed = _gate(ports, team, folder, a.zone, ccjin, merged, owed, a.fresh)
    finally:
        for step, refused in owed.items():
            _after_lock(ports, team, folder, a.zone, step, refused)
    if not passed:
        print(f"zit {a.zone}: FAIL")
        sys.exit(GATE)
    print(f"zit {a.zone}: PASS")


def _folder_lock(ports: LandingPorts, team: Team, folder: Path, zone: str, ccjin: bool, partners: list[str]) -> tuple:
    """(an open context holding the zone's ZIT lock, (merge, ((zone, tip), ...))), entered once the zone folder is
    refreshed with wait False: alone, widen_folder (`ccwuji folder refresh` sets the zone's paths and brings the folder
    to the zone's tip) and (None, ()); with partners, refresh_with (`ccwuji folder refresh --with`, the folder on the
    merge of the zone's tip with each partner zone's tip, with their paths) and its answer. On a ccjin team the folder
    is then widened for the run by its checks' covers (widen_for_run, after the refresh so ccjin reads the tested
    tree's jin.toml; a whole-tree folder, ".", needs none and ccwuji refuses "." as a widen path). When a call raises
    ccwuji's busy answer for its folders or op-log lock, it waits with no deadline (ccwuji_folder_retry, SPEC v5.5 §4
    step 1) with the ZIT lock released, so joins of the zone do not wait behind that hold; the successful try's lock
    stays held for the caller's run. The refresh and widen_for_run are called with wait False, and a busy answer from
    either is retried with the ZIT lock released. Any other exception releases the lock and propagates."""
    key = f"zone/{zone}"

    def attempt() -> tuple:
        with ExitStack() as stack:
            stack.enter_context(ports.history.zit_lock(team.repo, key))
            merged = (None, ())
            if partners:
                merged = ports.history.refresh_with(folder, partners, wait=False)
            else:
                ports.history.widen_folder(folder, zone_folder_paths(ports, team, zone), wait=False)
            if ccjin:
                ports.history.widen_for_run(folder, [path for path in zone_folder_paths(
                    ports, team, zone, checks_folder=folder) if path != "."], wait=False)
            return stack.pop_all(), merged

    return ccwuji_folder_retry(ports, attempt, f"zit {zone}")


def _gate(ports: LandingPorts, team: Team, folder: Path, zone: str, ccjin: bool, merged: tuple, owed: dict, fresh: bool) -> bool:
    """Run G4 under the run's ZIT lock and do what follows it there, in order: the refresh back, _carry, remove_joined
    on a pass, the narrow. Each owed step done leaves owed; a refused one keeps its JjError there for _after_lock.
    A set run whose refresh back is refused does not stand: _carry commits no receipts, remove_joined is not run, one
    stderr line says zit must run again, and the result is a fail."""
    merge, tips = merged
    g4 = None
    try:
        try:
            commit = (merge or zone_run_tip(ports, folder, zone)) if ccjin or jin2(team.m) else None
            passed, g4 = _run(ports, team, folder, zone, commit, merge, fresh)
        finally:
            _settle(ports, owed, _refresh_back, folder)
        back = _refresh_back not in owed
        if g4:
            _carry(ports, team, folder, zone, {**g4, "with": dict(tips)} if tips else g4, back)
        if not back:
            print(f"zit {zone}: zone folder not brought back to its zone, so the run does not stand: run zit again",
                  file=sys.stderr)
            return False
        if passed:
            remove_joined(ports, team, zone)
        return passed
    finally:
        _settle(ports, owed, _narrow_folder, folder)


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


def _narrow_folder(ports: LandingPorts, folder: Path) -> None:
    # wait False: a busy narrow raises, and the wait happens in ccwuji_folder_retry with the ZIT lock released
    # (_after_lock; from _gate's _settle the refusal is kept in owed).
    ports.history.narrow_folder(folder, wait=False)


_NOT_DONE = {_refresh_back: "zone folder not brought back to its zone", _narrow_folder: "zone folder not narrowed"}


def _run(ports: LandingPorts, team: Team, folder: Path, zone: str, commit: str | None, merge: str | None,
         fresh: bool) -> tuple[bool, dict | None]:
    """Run G4 in folder, on the tested tree: (passed, None) from plain_zit_run when commit is None (no ccjin), else
    ccjin_zit's pass (exit 0, or None: no zone check and no test file, ccjin not run; 8, a test file and no zone
    check, fails) and its G4 entry: the tested commit, the exit and, after exit 0, the receipts file set since the run
    began and the paths changed outside validation/jin/ (_left_out; on a set run, against the merge). With fresh,
    ccjin_zit runs every check whose last receipt is not proven fresh first (SPEC v5.5 §6 step 2); without it, the
    checks whose last receipt failed, is broken, or is flaky where flaky does not count run fresh first (§8 step 3
    rule 2)."""
    if jin2(team.m):
        answer = gate(ports, team, folder, timing=("G4", commit, zone))
        return answer["exit"] == 0, {"commit": commit, "result_ids": result_ids(answer)}
    if commit is None:
        return plain_zit_run(ports, team, folder, zone, merge), None
    before = receipt_files(ports, folder)
    code = ccjin_zit(ports, team, folder, zone, fresh)
    g4 = {"commit": commit, "ccjin": code, "file_set": {}, "left_out": []}
    if code == 0:
        g4["file_set"] = receipts_file_set(before, receipt_files(ports, folder))
        g4["left_out"] = _left_out(ports, folder, merge)
    return code in (0, None), g4


def _left_out(ports: LandingPorts, folder: Path, merge: str | None) -> list[str]:
    """The paths outside validation/jin/ the folder changed, untracked files included and a rename by its new path:
    alone, as git's status lists them against the zone's HEAD; on a set run, against the merge the folder stands on
    (git diff --name-only <merge>, then git ls-files --others), since HEAD stays on the zone and status would list
    the partners' content as changes."""
    git = ports.history_report
    if merge:
        paths = [*git(["diff", "--name-only", merge], folder).stdout.splitlines(),
                 *git(["ls-files", "--others", "--exclude-standard"], folder).stdout.splitlines()]
    else:
        status = git(["status", "--porcelain", "-uall"], folder).stdout.splitlines()
        paths = [line[3:].split(" -> ")[-1] for line in status]
    return [path for path in paths if not path.startswith("validation/jin/")]


def _carry(ports: LandingPorts, team: Team, folder: Path, zone: str, g4: dict, back: bool) -> None:
    """Commit a ccjin G4's receipts on the zone (commit_receipts) when the folder is back on its zone, print them, and
    write the G4 row in landed.log; a set run's row carries the merge it tested as "commit" and each partner zone's
    tip under "with". A folder not back commits nothing (ccwuji refuses commit-files on the merge) and its row has
    "receipts": null."""
    if jin2(team.m):
        team.log({"time": now(ports), "zit": f"zone/{zone}", **g4})
        return
    receipts = ports.commit_receipts(folder, "G4", g4["file_set"]) if back else None
    if receipts:
        print(f"zit {zone}: receipts: G4 {receipts}")
    for path in g4["left_out"]:
        print(f"zit {zone}: left out of the receipts commit: {path}")
    team.log({"time": now(ports), "zit": f"zone/{zone}", **{key: g4[key] for key in g4 if key != "file_set"},
              "receipts": receipts})
