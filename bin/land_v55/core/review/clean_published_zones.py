# clean_published_zones: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clean_published_zones(team):
    """After a publish (SPEC-build-output-clean §2), each idle zone folder (<team.root>/zwt/<zone>) runs the
    repository's own `make clean` when the folder's Makefile has a `clean` target, then `make clean-builds` when it
    has that too. A Makefile with no `clean` target gets nothing here, `clean-builds` or not: that team keeps the idle
    clean (§2.4). A folder is idle when no open work order record of its zone (open_records) has a tree that is a
    directory (in v5.5 a lead works in its request folder, so this is also the running-lead check) and its zone's ZIT
    lock is free, taken without waiting. A folder that is not idle is left for the next publish. A target that fails
    is one stderr line naming the folder and the target, and the next folder goes on."""
    zones = team.root / "zwt"
    if not zones.is_dir():
        return
    busy = {rec["zone"] for _, rec in open_records(team) if Path(rec["tree"]).is_dir()}
    for folder in (p for p in zones.iterdir() if p.is_dir() and p.name not in busy):
        try:
            with codeteam_jj.zit_lock(team.repo, f"zone/{folder.name}", lock=try_exclusive):
                _clean_published_folder(folder)
        except BlockingIOError:      # the zone's ZITs hold the lock: its build output is in use
            continue


def _clean_published_folder(folder):
    """`make clean` when the folder's Makefile has it, then `make clean-builds` when it has that too; stops at the
    first target missing or failed, so no `clean` target means no `clean-builds` either."""
    # MAKEFILES would pull zone.mk into the probe and the run; the repository's own Makefile alone decides.
    env = {k: v for k, v in os.environ.items() if k != "MAKEFILES"}
    for target in ("clean", "clean-builds"):
        dry = subprocess.run(["make", "-n", "--no-print-directory", target], cwd=folder, env=env,
                             capture_output=True, text=True)
        if not make_has_check(dry.returncode, dry.stderr):
            return
        done = subprocess.run(["make", "--no-print-directory", target], cwd=folder, env=env,
                              capture_output=True, text=True)
        if done.returncode != 0:
            print(f"publish clean: {folder}: make {target} failed (exit {done.returncode})", file=sys.stderr)
            return
