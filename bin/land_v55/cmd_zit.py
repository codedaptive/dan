from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_zit(team, a):
    """Run the zone's integration tests in its folder on the zone's newest commit, holding the zone's ZIT lock so no
    join moves the zone meanwhile (SPEC v5.5 §6; §5 step 1, G3). A zone in a landing set exits 2 first (zone_set:
    landing sets wait for wave B). The ZIT lock is taken for each try of the folder refresh (_folder_lock), released
    while it waits after a call answers busy on ccwuji's folders lock (SPEC v5.5 §4 step 1), and kept from the
    successful try through the run. A wait inside a ccwuji call (`folder refresh` blocks until the lock frees) or in
    widen_for_run or narrow_folder (codeteam_ccwuji polls) holds the ZIT lock.
    The refresh (`ccwuji folder refresh`, through widen_folder) sets the folder's paths and brings it to the zone's
    tip; on a ccjin team the folder is then widened for this run by the tracked covers of each check a zone path falls
    under (widen_for_run, SPEC v5.5 §11 step 4). On a pass, still under the lock, it removes any of the zone's joined
    request folders whose removal at join failed (remove_joined). On a ccjin team the folder is narrowed back after
    the run, pass, fail or error, still under the run's ZIT lock, so the next G4 run cannot widen between this run and
    the narrow and have its covers taken back (SPEC v5.5 §11 step 1). A narrow refused as busy is tried again once the lock
    is released, each try under the ZIT lock again (_narrow, SPEC v5.5 §4 step 1). A team that runs ccjin
    (runs_ccjin) runs ccjin instead (_run), and its receipts and G4 row are written (_carry): the tested zone tip and
    the paths left out are read with git and the receipts are committed on the zone through commit_files
    (commit_receipts). Exit 0 pass, 3 fail (the FAIL line follows the narrow); 1 for a library failure; 2 for a set
    member."""
    host.require_v55("zit", team)
    ccjin = host.runs_ccjin(team)
    folder = host.existing_zone_folder(team, "zit", a.zone)
    key = f"zone/{a.zone}"
    host.zone_set(team, a.zone)
    passed = False
    unnarrowed, refused = ccjin, None
    try:
        # jj_failures outside the lock's retry, so a busy refusal reaches ccwuji_folder_retry first.
        with host.jj_failures(f"zit {a.zone}"), _folder_lock(team, folder, a.zone, ccjin):
            try:
                passed, g4 = _run(team, folder, a.zone, _tip(folder, key) if ccjin else None)
                if g4:
                    _carry(team, folder, a.zone, g4)
                if passed:
                    host.remove_joined(team, a.zone)
            finally:
                if ccjin:
                    try:
                        _narrow_folder(folder)
                        unnarrowed = False
                    except host.codeteam_jj.JjError as e:
                        refused = e
    finally:
        if unnarrowed:
            _narrow(team, folder, a.zone, refused)
    if not passed:
        print(f"zit {a.zone}: FAIL")
        host.sys.exit(host.GATE)
    print(f"zit {a.zone}: PASS")


def _folder_lock(team: Team, folder: Path, zone: str, ccjin: bool) -> ExitStack:
    """An open context holding the zone's ZIT lock, entered once the zone folder is refreshed (widen_folder with wait
    False: `ccwuji folder refresh` sets the zone's paths and brings the folder to the zone's tip), and on a ccjin team
    widened for the run by its checks' covers (widen_for_run, after the refresh so ccjin reads the zone tip's
    jin.toml; a whole-tree folder, ".", needs none and ccwuji refuses "." as a widen path). When a call raises ccwuji's
    busy answer for its folders lock, it waits with no deadline (ccwuji_folder_retry, SPEC v5.5 §4 step 1) with the
    ZIT lock released, so joins of the zone do not wait behind that hold; the successful try's lock stays held for the
    caller's run. `ccwuji folder refresh` itself blocks until the folders lock frees, and widen_for_run polls
    (codeteam_ccwuji, wait True), both with the ZIT lock held. Any other exception releases the lock and propagates."""
    key = f"zone/{zone}"

    def attempt() -> ExitStack:
        with host.ExitStack() as stack:
            stack.enter_context(host.codeteam_jj.zit_lock(team.repo, key))
            host.codeteam_jj.widen_folder(folder, host.zone_folder_paths(team, zone), wait=False)
            if ccjin:
                host.codeteam_jj.widen_for_run(folder, [path for path in host.zone_folder_paths(
                    team, zone, checks_folder=folder) if path != "."])
            return stack.pop_all()

    return host.ccwuji_folder_retry(attempt, f"zit {zone}")


def _narrow(team: Team, folder: Path, zone: str, refused: Exception | None) -> None:
    """Narrow the folder after the run's ZIT lock is released: refused is the narrow's answer under that lock
    (None when the refresh failed and no narrow was tried). ccwuji_folder_retry judges it first, so a busy refusal on
    ccwuji's folders lock waits with the ZIT lock released and each further try takes the ZIT lock for its own narrow
    (SPEC v5.5 §4 step 1, §11 step 1). Best effort: any other failure is one stderr line and the run's result stands,
    since the next zit's refresh resets the folder's paths anyway."""
    pending = [refused] if refused else []

    def attempt() -> None:
        if pending:
            raise pending.pop()
        with host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}"):
            _narrow_folder(folder)

    try:
        host.ccwuji_folder_retry(attempt, f"zit {zone}")
    except host.codeteam_jj.JjError as e:
        print(f"zit {zone}: zone folder not narrowed: {e}", file=host.sys.stderr)


def _narrow_folder(folder: Path) -> None:
    # narrow_folder has no wait argument: it polls a held lock inside the call (codeteam_ccwuji, wait True), so that
    # wait happens here, not in ccwuji_folder_retry with the ZIT lock released.
    host.codeteam_jj.narrow_folder(folder)


def _run(team: Team, folder: Path, zone: str, commit: str | None) -> tuple[bool, dict | None]:
    """Run G4 in folder, on the tested tree: (passed, None) from zit_passes when commit is None (no ccjin), else
    ccjin_zit's pass (exit 0, or None: no zone check and no test file, ccjin not run; 8, a test file and no zone
    check, fails) and its G4 entry: the tested commit, the exit and, after exit 0, the receipts file set since the run
    began and the paths changed outside validation/jin/ (_left_out)."""
    if commit is None:
        return host.zit_passes(team, folder, zone), None
    before = host.receipt_files(folder)
    code = host.ccjin_zit(team, folder, zone)
    g4 = {"commit": commit, "ccjin": code, "file_set": {}, "left_out": []}
    if code == 0:
        g4["file_set"] = host.receipts_file_set(before, host.receipt_files(folder))
        g4["left_out"] = _left_out(folder)
    return code in (0, None), g4


def _tip(folder: Path, key: str) -> str:
    """The commit ID of key (zone/<zone>), from git's rev-parse."""
    return host.codeteam_jj._git(["rev-parse", key], folder).stdout.strip()


def _left_out(folder: Path) -> list[str]:
    """The paths outside validation/jin/ the folder changed, as git's status lists them, untracked files included and
    a rename by its new path."""
    status = host.codeteam_jj._git(["status", "--porcelain", "-uall"], folder).stdout.splitlines()
    return [path for path in (line[3:].split(" -> ")[-1] for line in status) if not path.startswith("validation/jin/")]


def _carry(team: Team, folder: Path, zone: str, g4: dict) -> None:
    """Commit a ccjin G4's receipts on the zone (commit_receipts), print them, write the G4 row in landed.log."""
    receipts = host.commit_receipts(folder, "G4", g4["file_set"])
    if receipts:
        print(f"zit {zone}: receipts: G4 {receipts}")
    for path in g4["left_out"]:
        print(f"zit {zone}: left out of the receipts commit: {path}")
    team.log({"time": host.now(), "zit": f"zone/{zone}", **{key: g4[key] for key in g4 if key != "file_set"},
              "receipts": receipts})
