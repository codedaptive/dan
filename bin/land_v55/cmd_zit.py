from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_zit(team, a):
    """Run the zone's integration tests in its folder on the zone's newest commit, holding the zone's ZIT lock so no
    join moves the zone meanwhile (SPEC v5.5 §6; §5 step 1, G3). A zone in a landing set exits 2 first (zone_set:
    landing sets wait for wave B). The ZIT lock is taken for each try of the folder refresh (_folder_lock), released
    while it waits for ccwuji's folders lock (SPEC v5.5 §4 step 1), and kept from the successful try through the run.
    The folder is refreshed to the zone's paths (`ccwuji folder refresh`, through widen_folder). On a pass it removes
    any of the zone's joined request folders whose removal at join failed (remove_joined). A team that runs ccjin
    (runs_ccjin) runs ccjin instead (_run), and its receipts and G4 row are written (_carry): the tested zone tip and
    the paths left out are read with git and the receipts are committed on the zone through commit_files
    (commit_receipts). Exit 0 pass, 3 fail; 1 for a library failure; 2 for a set member."""
    host.require_v55("zit", team)
    ccjin = host.runs_ccjin(team)
    folder = host.existing_zone_folder(team, "zit", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    host.zone_set(team, a.zone)
    # jj_failures outside the lock's retry, so a busy refusal reaches ccwuji_folder_retry first.
    with host.jj_failures(f"zit {a.zone}"), _folder_lock(team, folder, a.zone, cfg):
        passed, g4 = _run(team, folder, a.zone, cfg, _tip(folder, key, cfg) if ccjin else None)
        if g4:
            _carry(team, folder, a.zone, g4, cfg)
        if not passed:
            print(f"zit {a.zone}: FAIL")
            host.sys.exit(host.GATE)
        host.remove_joined(team, a.zone, cfg)
    print(f"zit {a.zone}: PASS")


def _folder_lock(team: Team, folder: Path, zone: str, cfg: Path) -> ExitStack:
    """An open context holding the zone's ZIT lock, entered once the zone folder is refreshed (zone_folder_paths) and
    put on zone/<zone>. While ccwuji refuses the refresh or the put because its folders lock is held, it waits with
    no deadline (ccwuji_folder_retry, SPEC v5.5 §4 step 1). The ZIT lock is taken for each try only and released
    before the wait, so joins of the zone do not wait behind another op's hold on ccwuji's folders lock; the
    successful try's lock stays held for the caller's run. Any other exception releases the lock and propagates."""
    key = f"zone/{zone}"

    def attempt() -> ExitStack:
        with host.ExitStack() as stack:
            stack.enter_context(host.codeteam_jj.zit_lock(team.repo, key))
            host.codeteam_jj.widen_folder(folder, host.zone_folder_paths(team, zone), config=cfg)
            host.codeteam_jj.put_folder_on(folder, key, config=cfg)
            return stack.pop_all()

    return host.ccwuji_folder_retry(attempt, f"zit {zone}")


def _run(team: Team, folder: Path, zone: str, cfg: Path, commit: str | None) -> tuple[bool, dict | None]:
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
        g4["left_out"] = _left_out(folder, cfg)
    return code in (0, None), g4


def _tip(folder: Path, key: str, cfg: Path) -> str:
    """The commit ID of key (zone/<zone>), from git's rev-parse."""
    return host.codeteam_jj._git(["rev-parse", key], folder, cfg, None).stdout.strip()


def _left_out(folder: Path, cfg: Path) -> list[str]:
    """The paths outside validation/jin/ the folder changed, as git's status lists them, untracked files included and
    a rename by its new path."""
    status = host.codeteam_jj._git(["status", "--porcelain", "-uall"], folder, cfg, None).stdout.splitlines()
    return [path for path in (line[3:].split(" -> ")[-1] for line in status) if not path.startswith("validation/jin/")]


def _carry(team: Team, folder: Path, zone: str, g4: dict, cfg: Path) -> None:
    """Commit a ccjin G4's receipts on the zone (commit_receipts), print them, write the G4 row in landed.log."""
    receipts = host.commit_receipts(folder, "G4", g4["file_set"], cfg)
    if receipts:
        print(f"zit {zone}: receipts: G4 {receipts}")
    for path in g4["left_out"]:
        print(f"zit {zone}: left out of the receipts commit: {path}")
    team.log({"time": host.now(), "zit": f"zone/{zone}", **{key: g4[key] for key in g4 if key != "file_set"},
              "receipts": receipts})
