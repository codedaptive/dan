from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wo_cut_folder(team: Team, zone: str, wo: str, paths: list[str] | None) -> Path:
    """A request folder from the zone's folder, and its record. It starts with an APFS clone (clonefile) of whichever
    of the zone folder's DerivedData and cargo-target exist, so that build output takes no new space until written;
    where the volume cannot clone, it starts without them. After a clone, the files unchanged from the zone folder take
    its mtimes, so, where the zone folder's build is current, the cloned build output is no longer older than them
    (slow#31 cause 2); other causes can still rebuild crates. No index at creation (the index is seeded lazily:
    SPEC §3); the manifest's [land] prepare runs in it. While the zone's landing set (zone_set) is open (not
    set_published), every request cut in a member zone is cut on a merge of the zone with each partner zone's newest
    commit (§17 step 2), holding the partners' paths too, its record taking set_member_keys. The record also keeps
    cut_paths, the paths as given (None: the whole zone), beside its expanded paths, so a widen re-expands them. The
    expanded paths are zone_folder_paths' (and the partners' under a set) and then the files the zone's ccjin unit and
    zone checks cover at the tips of the zone and its partners (covered_check_files), so `ccjin run` in the request
    folder finds them. The folder is added with the zone paths, then widened with the covered files (widen_folder,
    which adds them in batches). The zone folder's add or widen, the request folder's add and its widen each wait,
    with no deadline, while ccwuji refuses them because its folders lock is held (ccwuji_folder_retry), so a cut
    beside another folder op waits for it instead of failing."""
    cfg = host.jj_config(team)
    host.ensure_jj_repo(team, cfg)
    zone_folder, bookmark = host.ensure_zone_folder(team, zone, cfg, wait=True)
    path = team.root / "wo" / zone / wo
    path.parent.mkdir(parents=True, exist_ok=True)            # jj makes the workspace folder, never its parent
    host.root_links(team, path)
    base = host.out(team.repo, "rev-parse", bookmark)
    rec = {"wo": wo, "zone": zone, "tree": str(path), "workspace": f"rwt-{wo}", "zone_folder": str(zone_folder),
           "bookmark": bookmark, "paths": host.zone_folder_paths(team, zone, paths), "cut_paths": paths,
           "cut": host.now(), "base": base, "zone_boundary": base, "v55": True}
    landing_set = host.zone_set(team, zone)
    if landing_set and not host.set_published(team, landing_set):
        rec.update(host.set_member_keys(team, landing_set, zone_folder, rec, cfg))
    zone_paths = rec["paths"]
    covers = host.covered_check_files(team, zone, zone_folder, [zone, *rec.get("partners", [])])
    rec["paths"] = list(dict.fromkeys([*zone_paths, *covers]))
    # The record first, as the git cut does: a failed add that left a folder leaves a record folder-remove --force
    # can retire; one that made nothing leaves no record.
    team.save_wo(rec)
    try:
        host.ccwuji_folder_retry(lambda: host.codeteam_jj.add_request_folder(
            team.repo, zone_folder, path, rec["workspace"], rec.get("merge_parents", bookmark), zone_paths, config=cfg),
            f"wo-cut {wo}")
        if covers:
            host.ccwuji_folder_retry(lambda: host.codeteam_jj.widen_folder(path, covers, config=cfg), f"wo-cut {wo}")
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

