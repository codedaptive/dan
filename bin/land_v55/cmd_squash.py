from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_squash(team, a):
    """Squash the zone's work since base into one change on base (SPEC v5.5 §7.1), or, while its last squash is still
    out, fold the new work into that squash (settled S-2); a non-empty -m then also replaces that squash's
    description. Exit 0 clean, 2 conflicted, 3 when other folders' working copies sit on the work it would rewrite:
    the wait line (stderr) names them; run squash again once they have joined and zit has passed. Exit 1 when the
    squash out is divergent, or not on base yet with no request folder open on it (exit 3, the wait line, when one
    is); nothing moves on these (rework's refusals; the message says what to do). Exit 3, with nothing made, for a
    landing set member a partner of which holds other content than the commit its last G4 pass ran with, whose own
    zone has moved onto a new origin since that pass, or that has no G4 pass (with its origin) on record (_require_g4,
    SPEC v5.5 §17 step 4); a squash, rework or relabel on the same origin, the member's or a partner's, needs no new
    pass. A set member first puts back on their own zones the partner folders a G4 run left on its merge
    (partner_folders_home), so they do not hold the squash.
    Each --fixes ID must be an open finding, or for a slow#N ID an open slow-tests follow-up, checked before any jj
    call (exit 1); the squash or rework records them under its change ID (record_fixes), and its publish closes
    them."""
    host.require_v55("squash", team)
    fixes = _open_fixes(team, a)
    folder = host.existing_zone_folder(team, "squash", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    origin = team.m.get("base", "main")
    # The choice and the act share one hold of the ZIT lock; its flock is not re-entrant, so the library's own
    # squash and rework are told not to take it again (squash_out takes no lock).
    # FoldersOpen is looked up at call time so a share/codeteam_jj.py without it still runs: an empty tuple catches
    # nothing.
    # It is caught inside jj_failures, which would turn it into exit 1, and reported once the lock is released.
    folders = None
    with host.jj_failures(f"squash {a.zone}"), host.codeteam_jj.zit_lock(team.repo, key):
        zone_set = host.zone_set(team, a.zone)
        _require_g4(team, a.zone, zone_set, folder, cfg)
        host.partner_folders_home(team, a.zone, zone_set, cfg)
        try:
            if host.codeteam_jj.squash_out(team.repo, folder, origin, key, config=cfg):
                # A message becomes the squash's description; with nothing to fold, rework then relabels instead
                # of refusing. Only a non-empty -m is passed: rework refuses "" (it would wipe the description),
                # and an empty -m already means "no message" on the first-squash path below.
                relabel = {"message": a.message} if a.message else {}
                verb, made = "rework", host.codeteam_jj.rework(team.repo, folder, origin, key, config=cfg,
                                                          lock=lambda path: host.nullcontext(), **relabel)
            else:
                verb, made = "squash", host.codeteam_jj.squash(team.repo, folder, origin, key,
                                                          a.message or f"squash {key}", config=cfg,
                                                          lock=lambda path: host.nullcontext())
        except getattr(host.codeteam_jj, "FoldersOpen", ()) as e:
            folders = e.folders
    if folders is not None:
        host.die(f"squash {a.zone} waits: folders open on its work: {', '.join(folders)}; join them first: "
                 "the squash waits until they have joined and zit has passed", host.GATE)
    host.record_fixes(team, made.change_id, fixes)
    print(f"{verb} {made.change_id} {made.commit_id}{' conflicted' if made.conflicted else ''}")
    if made.conflicted:
        host.sys.exit(host.CONFLICT)


def _require_g4(team: Team, zone: str, zone_set: dict | None, folder: Path, cfg: Path) -> None:
    """For a landing set member, die (exit 3) unless each partner zone holds the content the zone's last G4 pass ran
    with, and the zone's origin (the newest base commit in zone/<zone>'s ancestry) is the one that pass recorded: the
    members land together, so the squash must hold work that passed its ZITs beside the partners' work as it now
    stands, on the origin it now stands on. A partner whose commit differs from the recorded one passes when the two
    trees are equal (_partner_moved): its own squash, rework or relabel on the same origin keeps its tree. The origin,
    not the zone's own commit, tells a move (SPEC v5.5 §6 step 5): a squash or rework replaces the zone's commits but
    keeps their origin, while a rebase onto a new base commit changes it. A member with no G4 pass, or a pass recorded
    without an origin, waits the same way. A zone in no set (zone_set None) passes."""
    if not zone_set:
        return
    g4 = zone_set["g4"].get(zone, {})
    recorded = g4.get("partners", {})
    if any(partner not in recorded or _partner_moved(folder, partner, recorded[partner], cfg)
           for partner in zone_set["partners"]):
        host.die(f"squash {zone}: a partner zone moved since G4; run zit again (zit {zone}); a member with no G4 "
                 "pass on record waits the same way", host.GATE)
    origin = host.codeteam_jj._log(folder, f"heads(::zone/{zone} & ::{team.m.get('base', 'main')})", "commit_id",
                                   cfg, None)
    if g4.get("origin") != origin:
        host.die(f"squash {zone}: zone/{zone} moved onto a new origin since G4; run zit again (zit {zone})", host.GATE)


def _partner_moved(folder: Path, partner: str, recorded: str, cfg: Path) -> bool:
    """True when zone/<partner> is not the recorded commit and its tree differs from that commit's: jj diff between
    them lists a path."""
    if host.codeteam_jj._log(folder, f"zone/{partner}", "commit_id", cfg, None) == recorded:
        return False
    return bool(host.codeteam_jj._jj(["diff", "--from", recorded, "--to", f"zone/{partner}", "--name-only"], folder,
                                     cfg, None).stdout.strip())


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
