from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_zit(team, a):
    """Run the zone's integration tests in its folder on the zone's newest commit, holding the zone's ZIT lock so no
    join moves the zone meanwhile (SPEC v5.5 §6, §5.4). The folder is first widened to the zone's paths, its deps',
    root_files and the conftest.py files above them, so a folder made earlier builds. For the run only it is also
    widened with each file of the zone's tip that one of the zone's own owns globs matches (_tip_owned,
    owned_glob_matches). Under jj the zone's paths are read from the tree of zone/<zone>'s commit, so the first
    widen already holds those matches and this one normally adds none. Only matching files are added, never a glob's
    whole directory, which would bring other lanes' files into the walled folder. After the run, pass or fail, the
    folder loses exactly the paths that widen added (_narrow), so join and squash see the zone folder as before.
    Under history "mr" widen_folder ignores the paths (it runs `mr folder refresh`). A zone in a landing set runs
    them on the merge with its partner zones instead (_zit_on_merge, SPEC v5.5 §17 step 4), and its pass is recorded
    for the set unless the set has ended meanwhile (_record_g4). On a pass it removes any of the zone's joined
    request folders whose removal at join failed (remove_joined). A team that runs ccjin (runs_ccjin) runs ccjin
    instead (_run), and its receipts and G4 row are written (_carry); under history "mr" its zit is refused (exit 5)
    before any jj call: receipts have no git form there. Exit 0 pass, 3 fail."""
    host.require_v55("zit", team)
    ccjin = host.runs_ccjin(team)
    if ccjin and host.codeteam_jj.history() == "mr":
        host.die(f"zit {a.zone} refused: ccjin receipts have no git form under history mr yet (jin.toml in root_files)")
    folder = host.existing_zone_folder(team, "zit", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    zone_set = host.zone_set(team, a.zone)
    with host.jj_failures(f"zit {a.zone}"), host.codeteam_jj.zit_lock(team.repo, key):
        host.codeteam_jj.widen_folder(folder, host.zone_folder_paths(team, a.zone), config=cfg)
        if zone_set:
            passed, g4 = _zit_on_merge(team, folder, a.zone, zone_set, cfg, ccjin)
        else:
            host.codeteam_jj.put_folder_on(folder, key, config=cfg)
            # No owned glob match: no widen, so a zone with none makes no jj call for it.
            tip = _tip_owned(team, folder, a.zone, cfg)
            added = host.codeteam_jj.widen_folder(folder, tip, config=cfg) if tip else ()
            try:
                passed, g4 = _run(team, folder, a.zone, cfg,
                                  host.codeteam_jj._log(folder, key, "commit_id", cfg, None) if ccjin else None)
            finally:
                _narrow(folder, added, cfg)
        if g4:
            _carry(team, folder, a.zone, g4, cfg)
        if not passed:
            print(f"zit {a.zone}: FAIL")
            host.sys.exit(host.GATE)
        host.remove_joined(team, a.zone, cfg)
    print(f"zit {a.zone}: PASS")


def _run(team: Team, folder: Path, zone: str, cfg: Path, commit: str | None) -> tuple[bool, dict | None]:
    """Run G4 in folder, on the tested tree: (passed, None) from zit_passes when commit is None (no ccjin), else
    ccjin_zit's pass (exit 0, or None: no zone tests, ccjin not run) and its G4 entry: the tested commit, the exit and,
    after exit 0, the receipts file set since the run began and the paths jj sees changed outside validation/jin/."""
    if commit is None:
        return host.zit_passes(team, folder, zone), None
    before = host.receipt_files(folder)
    code = host.ccjin_zit(team, folder, zone)
    g4 = {"commit": commit, "ccjin": code, "file_set": {}, "left_out": []}
    if code == 0:
        g4["file_set"] = host.receipts_file_set(before, host.receipt_files(folder))
        g4["left_out"] = host.codeteam_jj._jj(["diff", "-r", "@", "--name-only", '~root:"validation/jin"'], folder,
                                              cfg, None).stdout.splitlines()
    return code in (0, None), g4


def _carry(team: Team, folder: Path, zone: str, g4: dict, cfg: Path) -> None:
    """Commit a ccjin G4's receipts on the zone (commit_g4_receipts), print them, write the G4 row in landed.log."""
    receipts = host.commit_g4_receipts(folder, zone, g4["file_set"], cfg)
    if receipts:
        print(f"zit {zone}: receipts: G4 {receipts}")
    for path in g4["left_out"]:
        print(f"zit {zone}: left out of the receipts commit: {path}")
    team.log({"time": host.now(), "zit": f"zone/{zone}", "commit": g4["commit"], "ccjin": g4["ccjin"],
              "receipts": receipts, "left_out": g4["left_out"]})


def _zit_on_merge(team: Team, folder: Path, zone: str, zone_set: dict, cfg: Path,
                  ccjin: bool) -> tuple[bool, dict | None]:
    """G4 for a landing set member: widen the folder with each partner zone's paths and the zone tip's files its own
    owns globs match (_tip_owned, as cmd_zit does), put it on a new merge of the zone's and each partner's newest
    commit, and run G4 there (_run: the ZITs, or ccjin's zone checks for a ccjin team). Afterwards, pass or fail,
    the folder goes back on the zone alone and loses the paths this widen added (paths the zone's own folder already
    had stay), so the next request's join and the zone's squash see the zone folder as before. On a pass the commits
    the run used, the partners' trees and the zone's origin go in the set's "g4" record (_record_g4), which squash
    checks the partners' trees and the origin against."""
    partners = zone_set["partners"]
    added = host.codeteam_jj.widen_folder(
        folder, [*(path for partner in partners for path in host.zone_folder_paths(team, partner)),
                 *_tip_owned(team, folder, zone, cfg)], config=cfg)
    try:
        # Read once and merged by commit ID, so the record names exactly the commits the ZITs ran on even when a
        # partner zone moves during the run.
        commits = {name: host.codeteam_jj._log(folder, f"zone/{name}", "commit_id", cfg, None)
                   for name in (zone, *partners)}
        trees = host.commit_trees(team, {name: commits[name] for name in partners}, cfg)
        origin = host.codeteam_jj._log(folder, f"heads(::zone/{zone} & ::{team.m.get('base', 'main')})",
                                       "commit_id", cfg, None)
        host.codeteam_jj._jj(["new", *commits.values()], folder, cfg, None)
        passed, g4 = _run(team, folder, zone, cfg, commits[zone] if ccjin else None)
    finally:
        host.codeteam_jj.put_folder_on(folder, f"zone/{zone}", config=cfg)
        _narrow(folder, added, cfg)
    if passed:
        _record_g4(team, zone_set["name"], zone, commits, trees, origin)
    return passed, g4


def _tip_owned(team: Team, folder: Path, zone: str, cfg: Path) -> list[str]:
    """The files of zone/<zone>'s commit (codeteam_jj.file_list) that one of the zone's wildcard owns entries
    matches, in jj's listing order; a zone with no wildcard entry (orc has no owns) gets none, and its tip is not
    listed; so does history "mr", whose widen_folder ignores paths and whose folders are not jj workspaces."""
    owns = team.zones.get(zone, [])
    if host.codeteam_jj.history() == "mr" or not any(ch in entry for entry in owns for ch in "*?["):
        return []
    listed = host.codeteam_jj.file_list(folder, f"zone/{zone}", config=cfg)
    return host.owned_glob_matches(owns, listed)


def _narrow(folder: Path, added: tuple[str, ...], cfg: Path) -> None:
    """Remove from the folder's sparse set exactly the paths a widen added (none: nothing runs)."""
    if added:
        host.codeteam_jj._jj(["sparse", "set", *(arg for path in added for arg in ("--remove", path))], folder, cfg,
                             None)


def _record_g4(team: Team, name: str, zone: str, commits: dict, trees: dict, origin: str) -> None:
    """Write the zone's G4 pass into set name's "g4": the zone's commit, each partner's, each partner's tree (which
    squash compares, so a partner's new commit with the same tree, such as its own squash, counts as unmoved), the
    zone's origin (the newest base commit in its ancestry, which squash compares to tell a move onto a new origin) and
    the time. The sets file is read again here, not taken from before the run, which narrows the window in which a
    partner's G4 written meanwhile is lost; no lock covers the read-modify-write, so two partner zits writing at once
    can still lose one pass. A lost pass is safe: squash then refuses for want of it and asks for zit again. A set
    ended or renamed during the run gets nothing: the pass is for a set that no longer exists, and the line says
    so."""
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text())
    if name not in sets:
        print(f"zit {zone}: set {name} is gone; the pass is not recorded")
        return
    sets[name]["g4"][zone] = {"zone": commits[zone],
                              "partners": {partner: commit for partner, commit in commits.items() if partner != zone},
                              "trees": trees,
                              "origin": origin,
                              "time": host.now()}
    host.save_record(path, sets)
