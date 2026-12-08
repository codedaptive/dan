from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_squash(team, a):
    """Squash the zone's work since base into one change on base (SPEC v5.5 §7.1), or, while its last squash is still
    out, fold the new work into that squash (settled S-2); a non-empty -m then also replaces that squash's description.
    Exit 0 clean. Exit 2, with nothing made, when a commit since origin, the tip included, is conflicted or the tip
    holds a .jjconflict-* path, naming the files and, for a clean tip, the fold (refuse_conflicted_squash, under history
    "jj", right after the G4 check); exit 2 also when the squash made is conflicted. A first squash takes the joined
    work and leaves in place the folders whose working copies sit on the zone's work (folders_on_work), naming them on
    stderr (none under history "ccwuji", whose squash leaves the zone where it is). A fold into a squash already out
    moves the zone's idle request folders on it onto the reworked squash, naming them on stderr, or exits 3 while a lead
    is running in one of them or another folder is open on it (rework_moving_folders says how). Exit 1 when the squash
    out is divergent, or not on base yet with no folder open on it that rework would wait for (exit 3, the wait line,
    when one is; a request folder of this zone with no lead running is set aside first, so it does not make the refusal
    exit 3); nothing moves on these (rework's refusals). Exit 3, with nothing made, for a landing set member whose
    partner zones' newest commits do not hold the trees its last G4 pass ran with (a partner's new commit with the same
    tree, such as its own squash, counts as unmoved; a pass recorded without trees is checked by the partners' commit
    IDs), whose own zone has moved onto a new origin since that pass, or that has no G4 pass (with its origin) on record
    (_require_g4, SPEC v5.5 §17 step 4); a relabel or rework on the same origin needs no new pass. A set member then
    puts back on their zones only the partner zone folders a G4 merge left, their ZIT lock free (partner_folders_home).
    The message it writes carries the Doc-Level lines of the commits it replaces (origin..zone/<zone>, read once under
    the lock), one per document at its highest level (with_doc_levels), so the docs pass still sees them; a line naming
    a document the squash's net change from origin leaves untouched (squash_paths, read under the lock only when a
    member line or -m names a document) is left out, and dropped from the description it keeps. A rework without -m
    rewrites the description only when that adds or drops a line, and under history "ccwuji" passes no message and adds
    no member level (ccwuji remakes the squash from its caller text). Each --fixes ID must be an open finding, or for a
    slow#N ID an open slow-tests follow-up, checked before any jj call (exit 1); the squash or rework records them under
    its change ID (record_fixes), after the IDs its zone holds from a withdrawn squash, and its publish closes them. A
    squash or rework that returns widens the zone folder to its zone's paths at the new commit (under history "ccwuji",
    on team.repo's disk), under the ZIT lock it holds (widen_zone_folder, held=True)."""
    host.require_v55("squash", team)
    fixes = _open_fixes(team, a)
    folder = host.existing_zone_folder(team, "squash", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    origin = team.m.get("base", "main")
    # The choice and the act share one hold of the ZIT lock (its flock is not re-entrant), so the library's squash
    # and rework are told not to take it again; squash_out takes none. FoldersOpen (only rework raises it) is looked
    # up at call time so a share/codeteam_jj.py without it still runs (an empty tuple catches nothing); caught inside
    # jj_failures (else exit 1), it and the squash out's folders with running leads are reported once the lock is free.
    folders, left, running, moved = None, (), (), ()
    with host.jj_failures(f"squash {a.zone}"), host.codeteam_jj.zit_lock(team.repo, key):
        zone_set = host.zone_set(team, a.zone)
        _require_g4(team, a.zone, zone_set, folder, cfg)
        host.refuse_conflicted_squash(a.zone, folder, origin, key, cfg)
        host.partner_folders_home(team, a.zone, zone_set, cfg)
        # On the rework path this range holds the squash out and the work since it, read before rework moves them;
        # squash_paths is read only when a line names a document (else nothing to filter).
        members = host.member_descriptions(team, folder, origin, key, cfg)
        changed = (host.squash_paths(team, folder, origin, key, cfg)
                   if any(path for path, _ in host.DOC_LEVEL.findall(f"{members}\n{a.message or ''}")) else None)
        try:
            if change := host.codeteam_jj.squash_out(team.repo, folder, origin, key, config=cfg):
                # A message becomes the squash's description, carrying the members' Doc-Level lines for the documents
                # the squash changes; with nothing to fold, rework then relabels instead of refusing. Only a non-empty
                # message is passed: rework refuses "" (it would wipe the description), and an empty -m already means
                # "no message" on the first-squash path below.
                relabel = _relabel(a.message, members, changed, folder, change, cfg)
                made, running, moved = host.rework_moving_folders(team, a.zone, folder, origin, key, change, cfg,
                                                                  relabel)
            else:
                left = host.folders_on_work(folder, origin, key, cfg)
                message = host.with_doc_levels(a.message or f"squash {key}", members, changed)
                made = host.codeteam_jj.squash(team.repo, folder, origin, key, message, config=cfg,
                                               lock=lambda path: host.nullcontext())
        except getattr(host.codeteam_jj, "FoldersOpen", ()) as e:
            folders = e.folders
        else:
            if not running:
                host.widen_zone_folder(team, a.zone, folder, cfg, held=True)
    if folders is not None:
        host.die(f"squash {a.zone} waits: folders open on its squash out: {', '.join(folders)}; join them first: "
                 "a fold into a squash out waits until they have joined and zit has passed", host.GATE)
    if running:
        host.die(f"squash {a.zone} waits: a lead is running in folders on its squash out: {', '.join(running)}; "
                 f"run squash {a.zone} again once its lead hands back, which moves them onto the squash", host.GATE)
    host.record_fixes(team, made.change_id, fixes, a.zone)
    print(f"{'rework' if change else 'squash'} {made.change_id} {made.commit_id}{' conflicted' * made.conflicted}")
    if moved:
        print(f"squash {a.zone}: moved onto the squash {made.change_id}: {', '.join(moved)}", file=host.sys.stderr)
    if left:
        # A request folder's join moves its work onto the squash; another workspace's work stays where it is.
        print(f"squash {a.zone}: left in place, folders on the zone's work: {', '.join(left)}", file=host.sys.stderr)
    if made.conflicted:
        host.sys.exit(host.CONFLICT)


def _relabel(message: str | None, members: str, changed: set[str] | None, folder: Path, change: str,
             cfg: Path) -> dict:
    """rework's message keyword: a non-empty -m with the members' Doc-Level lines for the paths in changed (all of
    them when changed is None); without one, the squash's current description with them, only when that adds a line
    or drops a line for a path not in changed, so a rework with no level to state or drop relabels nothing. The
    description is read only when the members name a level: members hold the squash out's own description, so a
    stale line in it is seen there. Under history "ccwuji", without -m, nothing: no jj change to read, no member level
    added (ccwuji remakes the squash from its caller text)."""
    if message:
        return {"message": host.with_doc_levels(message, members, changed)}
    if host.codeteam_jj.history() == "ccwuji" or not host.DOC_LEVEL.search(members):
        return {}
    description = host.codeteam_jj._log(folder, change, "description", cfg, None)
    carried = host.with_doc_levels(description, members, changed)
    return {"message": carried} if carried != description else {}


def _require_g4(team: Team, zone: str, zone_set: dict | None, folder: Path, cfg: Path) -> None:
    """For a landing set member, die (exit 3) unless each partner zone's newest commit holds the tree the zone's last
    G4 pass ran with, and the zone's origin (the newest base commit in zone/<zone>'s ancestry) is the one that pass
    recorded: the members land together, so the squash must hold work that passed its ZITs beside the partners' work
    as it now stands, on the origin it now stands on. Trees, not commit IDs, tell a partner's move: a partner's own
    squash makes a new commit with the same tree, which counts as unmoved, while new work changes the tree. A pass
    recorded without trees is checked by the partners' commit IDs instead, so a member with no G4 pass on record
    waits. The origin, not the zone's own commit, tells the zone's move (SPEC v5.5 §6 step 5): a squash or rework
    replaces the zone's commits but keeps their origin, while a rebase onto a new base commit changes it. A pass
    recorded without an origin waits the same way. A zone in no set (zone_set None) passes before any jj or git
    call."""
    if not zone_set:
        return
    g4 = zone_set["g4"].get(zone, {})
    current = {partner: host.codeteam_jj._log(folder, f"zone/{partner}", "commit_id", cfg, None)
               for partner in zone_set["partners"]}
    moved = (host.commit_trees(team, current, cfg) != g4["trees"] if "trees" in g4
             else g4.get("partners") != current)
    if moved:
        host.die(f"squash {zone}: a partner zone moved since G4; run zit again (zit {zone}); a member with no G4 "
                 "pass on record waits the same way", host.GATE)
    origin = host.codeteam_jj._log(folder, f"heads(::zone/{zone} & ::{team.m.get('base', 'main')})", "commit_id",
                                   cfg, None)
    if g4.get("origin") != origin:
        host.die(f"squash {zone}: zone/{zone} moved onto a new origin since G4; run zit again (zit {zone})", host.GATE)


def _open_fixes(team: Team, a) -> list[str]:
    """a.fixes in the order given, or die (exit 1): a slow#N ID must be an open entry of the slow-tests follow-ups
    (load_slow_tests), any other ID an open finding. A namespace without fixes (a caller other than the parser) fixes
    none."""
    fixes = getattr(a, "fixes", None) or []
    slow_open = None
    for fid in fixes:
        if host.re.fullmatch(r"slow#\d+", fid):
            if slow_open is None:
                slow_open = {x.get("id") for x in host.load_slow_tests(team) if x.get("state") == "open"}
            if fid not in slow_open:
                host.die(f"squash {a.zone} --fixes {fid}: no open slow-tests follow-up {fid} "
                         f"({host.slow_tests_path(team)})", 1)
        elif (host.find_finding(team, fid) or {}).get("state") != "open":
            host.die(f"squash {a.zone} --fixes {fid}: no open finding {fid} (see findings --open)", 1)
    return fixes
