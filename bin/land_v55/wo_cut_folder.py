from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wo_cut_folder(team: Team, zone: str, wo: str, paths: list[str] | None,
                  partners: list[str] | None = None) -> Path:
    """A request folder from the zone's folder, and its record. It starts with an APFS clone (clonefile) of whichever
    of the zone folder's DerivedData and cargo-target exist, so that build output takes no new space until written;
    where the volume cannot clone, it starts without them. After a clone, the files unchanged from the zone folder take
    its mtimes, so, where the zone folder's build is current, the cloned build output is no longer older than them
    (slow#31 cause 2); other causes can still rebuild crates. No index at creation (the index is seeded lazily:
    SPEC §3); the manifest's [land] prepare runs in it. The record also keeps cut_paths, the paths as given (None: the
    whole zone), beside its expanded paths (zone_folder_paths', which on a ccjin team also hold the covers of the
    checks they fall under, read from ccjin in the zone folder), so a widen re-expands them; the folder is added with
    them. With partners
    (ZONE or ZONE/REQUEST words, SPEC v5.5 §17 step 2) the folder sits on a merge of the zone's tip with each
    partner's side, and the record keeps the words as given under "partners"; a partner ccwuji refuses for a conflict
    raises JjError and makes no folder, so no record is left. A ZONE/REQUEST word reaches ccwuji as
    ZONE/rwt-REQUEST (wuji_partner). The zone folder's add or widen and the request folder's add each wait, with no
    deadline, while ccwuji refuses them because its folders or op-log lock is held (ccwuji_folder_retry), so a cut
    beside another folder op waits for it instead of failing.
    From the zone folder's ensure until the request folder's add has returned or raised, the cut holds the zone's ZIT
    lock (zit_lock, waiting for it) and tells ensure_zone_folder so (held=True; its flock is not re-entrant). So it
    waits behind zit, squash and join, and behind a zone-folder move after a publish (move_zones_onto), which only
    tries this lock and puts a busy zone off to a later pass: a cut and a move never overlap on one zone folder. The
    order is the ZIT lock, then the folder lock ensure_zone_folder takes. The clone and the prepare run after the
    release."""
    host.ensure_ccwuji_repo(team)
    with host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}"):
        zone_folder, bookmark = host.ensure_zone_folder(team, zone, wait=True, held=True)
        path = team.root / "wo" / zone / wo
        path.parent.mkdir(parents=True, exist_ok=True)            # the folder add makes the folder, never its parent
        host.root_links(team, path)
        base = host.out(team.repo, "rev-parse", bookmark)
        rec = {"wo": wo, "zone": zone, "tree": str(path), "workspace": f"rwt-{wo}", "zone_folder": str(zone_folder),
               "bookmark": bookmark, "paths": host.zone_folder_paths(team, zone, paths, checks_folder=zone_folder),
               "cut_paths": paths,
               "cut": host.now(), "base": base, "zone_boundary": base, "v55": True}
        if partners:
            rec["partners"] = partners
        # The record first, as the git cut does: a failed add that left a folder leaves a record folder-remove --force
        # can retire; one that made nothing leaves no record.
        team.save_wo(rec)
        try:
            host.ccwuji_folder_retry(lambda: host.codeteam_jj.add_request_folder(
                team.repo, zone_folder, path, rec["workspace"],
                [bookmark, *map(host.wuji_partner, partners)] if partners else bookmark, rec["paths"]), f"wo-cut {wo}")
        except (host.codeteam_jj.JjError, ValueError):
            if not path.exists():
                team.wo_file(wo).unlink()
            raise
    # The clone and prepare come before the exclude, as the git cut does, so the build output they bring is marked. A
    # failed prepare exits through die and leaves the folder and its record, which folder-remove --force retires.
    host.clone_build_output(zone_folder, path)
    host.prepare(team, path)
    # Q-58, S-11: marks, best effort, the request folder's build output that exists now;
    # the hourly sweep marks what builds make later.
    host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(path))
    _, refused = host.link_team_skills(path, team.root / "team" / "claude" / "skills")
    if refused:
        print(f"team skills not linked (the repo's .gitignore would show them): {', '.join(refused)}", file=host.sys.stderr)
    return path

