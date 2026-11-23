from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wo_cut_folder(team: Team, zone: str, wo: str, paths: list[str] | None) -> Path:
    """A request folder from the zone's folder, and its record. It starts with an APFS clone (clonefile) of whichever
    of the zone folder's DerivedData and cargo-target exist, so that build output takes no new space until written;
    where the volume cannot clone, it starts without them. No index at creation (the index is seeded lazily:
    SPEC §3); the manifest's [land] prepare runs in it. A landing set's member (zone_set) is cut on a merge of its
    zone with each partner zone's newest commit (§17 step 2), holding the partners' paths too."""
    cfg = host.jj_config(team)
    host.ensure_jj_repo(team, cfg)
    zone_folder, bookmark = host.ensure_zone_folder(team, zone, cfg)
    path = team.root / "wo" / zone / wo
    path.parent.mkdir(parents=True, exist_ok=True)            # jj makes the workspace folder, never its parent
    host.root_links(team, path)
    paths = host.zone_folder_paths(team, zone, paths)
    base = host.out(team.repo, "rev-parse", bookmark)
    rec = {"wo": wo, "zone": zone, "tree": str(path), "workspace": f"rwt-{wo}", "zone_folder": str(zone_folder),
           "bookmark": bookmark, "paths": paths, "cut": host.now(), "base": base, "zone_boundary": base, "v55": True}
    landing_set = host.zone_set(team, zone)
    if landing_set and {"zone": zone, "wo": wo} in landing_set["members"]:
        rec.update(_set_member(team, landing_set, zone_folder, rec, cfg))
    # The record first, as the git cut does: a failed add that left a folder leaves a record folder-remove --force
    # can retire; one that made nothing leaves no record.
    team.save_wo(rec)
    try:
        host.codeteam_jj.add_request_folder(team.repo, zone_folder, path, rec["workspace"],
                                            rec.get("merge_parents", bookmark), rec["paths"], config=cfg)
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


def _set_member(team: Team, landing_set: dict, zone_folder: Path, rec: dict, cfg: Path) -> dict:
    """A set member's record keys: the set's name, its partners, the merge's parents (the zone's newest commit, then
    each partner zone's, each partner's zone folder and bookmark ensured first) and the paths widened with each
    partner's zone folder paths. The parents are read from jj, whose bookmarks a join in another folder moves, and
    with --ignore-working-copy, so the zone folder, which may be running its ZITs, is never snapshotted."""
    partners = landing_set["partners"]
    for partner in partners:
        host.ensure_zone_folder(team, partner, cfg)
    paths = [*rec["paths"], *(p for partner in partners for p in host.zone_folder_paths(team, partner))]
    return {"v55_set": landing_set["name"], "partners": partners, "paths": list(dict.fromkeys(paths)),
            "merge_parents": [host.codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", bookmark,
                                                    "-T", "commit_id"], zone_folder, cfg, None).stdout
                              for bookmark in (rec["bookmark"], *(f"zone/{p}" for p in partners))]}
