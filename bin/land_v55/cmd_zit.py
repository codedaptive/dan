from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_zit(team, a):
    """Run the zone's integration tests in its folder on the zone's newest commit, holding the zone's ZIT lock so no
    join moves the zone meanwhile (SPEC v5.5 §6; §5 step 1, G3). The ZIT lock is taken for each try of the folder
    refresh (_folder_lock), released while it waits for ccwuji's folders lock (SPEC v5.5 §4 step 1), and kept from
    the successful try through the run and _narrow. The folder is first widened to the zone's paths, its
    deps', root_files and the conftest.py files above them, so a folder made earlier builds. For the run only it is also
    widened with the zone tip's files that one of its owns globs matches and the files its own commits added or changed
    since its origin that no other zone owns (_tip_owned), so a file a request joined outside the zone's owns entries
    runs too. The folder at rest holds only its zone paths, never a glob's or a file's whole directory, which would
    bring other lanes' files into the walled folder; the walls are on edits, and a zone may read any file, so for the
    run it also takes every file its ccjin zone checks cover (zit_cover_paths: directory and glob covers expanded
    against the zone tip's files, and its partners' for a set member), walked before the ZIT lock is taken. After the
    run, pass or fail, the folder loses exactly the paths that widen added (_narrow), so join and squash see the zone
    folder as before. Under history "ccwuji" widen_folder ignores the paths (it runs `ccwuji folder refresh`). A zone in
    a landing set runs them on the merge with its partner zones instead (_zit_on_merge, SPEC v5.5 §17 step 4), and its
    pass is recorded for the set unless the set has ended meanwhile (record_set_g4). On a pass it removes any of the
    zone's joined request folders whose removal at join failed (remove_joined). A team that runs ccjin (runs_ccjin)
    runs ccjin instead (_run), and its receipts and G4 row are written (_carry); under history "ccwuji" the tested
    zone tip and the paths left out are read with git and the receipts are committed on the zone through commit_files
    (commit_receipts), with no jj call. Exit 0 pass, 3 fail; 1 for a jj failure, or for a set member when a jj rewrite
    hid a zone commit it read for the merge before the merge was made (_zit_on_merge); 2 for a set member under
    history "ccwuji" (zone_set: landing sets wait there)."""
    host.require_v55("zit", team)
    ccjin = host.runs_ccjin(team)
    folder = host.existing_zone_folder(team, "zit", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    zone_set = host.zone_set(team, a.zone)
    covers = host.zit_cover_paths(team, a.zone, folder, [a.zone, *(zone_set["partners"] if zone_set else [])])
    # jj_failures outside the lock's retry, so a busy refusal reaches ccwuji_folder_retry first.
    with host.jj_failures(f"zit {a.zone}"), _folder_lock(team, folder, a.zone, zone_set, cfg):
        if zone_set:
            passed, g4 = _zit_on_merge(team, folder, a.zone, zone_set, cfg, ccjin, covers)
        else:
            # Nothing of the tip or covers to add (history "ccwuji", orc, or no such file): no widen.
            tip = list(dict.fromkeys([*_tip_owned(team, folder, a.zone, cfg), *covers]))
            added = host.codeteam_jj.widen_folder(folder, tip, config=cfg) if tip else ()
            try:
                passed, g4 = _run(team, folder, a.zone, cfg, _tip(folder, key, cfg) if ccjin else None)
            finally:
                _narrow(folder, added, cfg)
        if g4:
            _carry(team, folder, a.zone, g4, cfg)
        if not passed:
            print(f"zit {a.zone}: FAIL")
            host.sys.exit(host.GATE)
        host.remove_joined(team, a.zone, cfg)
    print(f"zit {a.zone}: PASS")


def _folder_lock(team: Team, folder: Path, zone: str, zone_set: dict | None, cfg: Path) -> ExitStack:
    """An open context holding the zone's ZIT lock, entered once the zone folder is refreshed: widened to the zone's
    paths (zone_folder_paths) and, for a zone in no landing set, put on zone/<zone>. While ccwuji refuses the widen or
    the put because its folders lock is held, it waits with no deadline (ccwuji_folder_retry, SPEC v5.5 §4 step 1).
    The ZIT lock is taken for each try only and released before the wait, so joins of the zone do not wait behind
    another op's hold on ccwuji's folders lock; the successful try's lock stays held for the caller's run. Any other
    exception releases the lock and propagates. Under history jj the busy refusal never occurs, so there is one try."""
    key = f"zone/{zone}"

    def attempt() -> ExitStack:
        with host.ExitStack() as stack:
            stack.enter_context(host.codeteam_jj.zit_lock(team.repo, key))
            host.codeteam_jj.widen_folder(folder, host.zone_folder_paths(team, zone), config=cfg)
            if not zone_set:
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
    """The commit ID of key (zone/<zone>): git's rev-parse under history "ccwuji", else jj's log."""
    if host.codeteam_jj.history() == "ccwuji":
        return host.codeteam_jj._git(["rev-parse", key], folder, cfg, None).stdout.strip()
    return host.codeteam_jj._log(folder, key, "commit_id", cfg, None)


def _left_out(folder: Path, cfg: Path) -> list[str]:
    """The paths outside validation/jin/ the folder changed: those jj's diff of @ lists, or under history "ccwuji"
    those git's status lists, untracked files included and a rename by its new path."""
    if host.codeteam_jj.history() != "ccwuji":
        return host.codeteam_jj._jj(["diff", "-r", "@", "--name-only", '~root:"validation/jin"'], folder, cfg,
                                    None).stdout.splitlines()
    status = host.codeteam_jj._git(["status", "--porcelain", "-uall"], folder, cfg, None).stdout.splitlines()
    return [path for path in (line[3:].split(" -> ")[-1] for line in status) if not path.startswith("validation/jin/")]


def _carry(team: Team, folder: Path, zone: str, g4: dict, cfg: Path) -> None:
    """Commit a ccjin G4's receipts on the zone (commit_receipts), print them, write the G4 row in landed.log (with
    "merge", the merge the checks ran on, for a set member)."""
    receipts = host.commit_receipts(folder, f"zone/{zone}", "G4", g4["file_set"], cfg)
    if receipts:
        print(f"zit {zone}: receipts: G4 {receipts}")
    for path in g4["left_out"]:
        print(f"zit {zone}: left out of the receipts commit: {path}")
    team.log({"time": host.now(), "zit": f"zone/{zone}", **{key: g4[key] for key in g4 if key != "file_set"},
              "receipts": receipts})


def _zit_on_merge(team: Team, folder: Path, zone: str, zone_set: dict, cfg: Path, ccjin: bool,
                  covers: list[str]) -> tuple[bool, dict | None]:
    """G4 for a landing set member: widen the folder with each partner zone's paths, the zone tip's files its own
    owns globs match, the zone's own changed files (_tip_owned) and covers (the zone's and partners' tip files its
    ccjin zone checks cover, zit_cover_paths), put it on a new merge of the zone's and each partner's newest commit,
    and run G4 there (_run: the ZITs, or ccjin's zone checks for a ccjin team, whose G4
    entry gets the merge's commit ID as "merge"). Afterwards, pass or fail, a ccjin team's merge change has its
    validation/jin/ put back to its parents' content, so no change left behind holds receipts, and the folder goes
    back on the zone alone and loses the paths this widen added (paths the zone's own folder already had stay), so
    the next request's join and the zone's squash see the zone folder as before. On a pass the commits the run used,
    the partners' trees and the zone's origin go in the set's "g4" record (record_set_g4), which squash checks the
    partners' trees and the origin against. A zone commit read for the merge that a jj rewrite has hidden by the time
    the merge is made raises JjError (current_commits) before any merge or run, rather than reviving it."""
    partners = zone_set["partners"]
    added = host.codeteam_jj.widen_folder(
        folder, [*(path for partner in partners for path in host.zone_folder_paths(team, partner)),
                 *_tip_owned(team, folder, zone, cfg), *covers], config=cfg)
    try:
        # Read once and merged by commit ID, so the record names exactly the commits the ZITs ran on even when a
        # partner zone moves during the run; one hidden by a rewrite before the merge is refused, not revived.
        commits = {name: host.codeteam_jj._log(folder, f"zone/{name}", "commit_id", cfg, None)
                   for name in (zone, *partners)}
        trees = host.commit_trees(team, {name: commits[name] for name in partners}, cfg)
        origin = host.codeteam_jj._log(folder, host.zone_origin(team, zone), "commit_id", cfg, None)
        host.current_commits(folder, list(commits.values()), cfg, exact=True)
        host.codeteam_jj._jj(["new", *commits.values()], folder, cfg, None)
        # Read before the run: a jj call after it snapshots the run's receipts into @, a new commit ID.
        merge = host.codeteam_jj._log(folder, "@", "commit_id", cfg, None) if ccjin else None
        passed, g4 = _run(team, folder, zone, cfg, commits[zone] if ccjin else None)
        g4 = g4 and {**g4, "merge": merge}
    finally:
        if ccjin:
            # The receipts reach the zone through its receipts commit (commit_receipts), not through this change.
            host.codeteam_jj._jj(["restore", "--", 'root:"validation/jin"'], folder, cfg, None)
        host.codeteam_jj.put_folder_on(folder, f"zone/{zone}", config=cfg)
        _narrow(folder, added, cfg)
    if passed:
        host.record_set_g4(team, zone_set["name"], zone, commits, trees, origin)
    return passed, g4


def _tip_owned(team: Team, folder: Path, zone: str, cfg: Path) -> list[str]:
    """From zone/<zone>'s file list (codeteam_jj.file_list, read once): the files one of the zone's wildcard owns
    entries matches (owned_glob_matches), then the zone's own changed files (zone_own_files), once each. An empty
    list for history "ccwuji", whose widen_folder ignores paths and whose folders are not jj workspaces, and for a zone
    the manifest does not name (orc, whose folder is the whole tree)."""
    if host.codeteam_jj.history() == "ccwuji" or zone not in team.zones:
        return []
    listed = host.codeteam_jj.file_list(folder, f"zone/{zone}", config=cfg)
    return list(dict.fromkeys([*host.owned_glob_matches(team.zones[zone], listed),
                               *host.zone_own_files(team, folder, zone, cfg, listed)]))


def _narrow(folder: Path, added: tuple[str, ...], cfg: Path) -> None:
    """Remove from the folder's sparse set exactly the paths a widen added (none: nothing runs)."""
    if added:
        for i in range(0, len(added), 200):   # in batches, like the widen (creator hotfix 12-07, moot #25255)
            host.codeteam_jj._jj(["sparse", "set", *(arg for path in added[i:i + 200] for arg in ("--remove", path))],
                                 folder, cfg, None)
