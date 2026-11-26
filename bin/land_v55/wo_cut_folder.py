from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wo_cut_folder(team: Team, zone: str, wo: str, paths: list[str] | None) -> Path:
    """A request folder from the zone's folder, and its record. It starts with an APFS clone (clonefile) of whichever
    of the zone folder's DerivedData and cargo-target exist, so that build output takes no new space until written;
    where the volume cannot clone, it starts without them. After a clone, the files unchanged from the zone folder take
    its mtimes, so, where the zone folder's build is current, the cloned build output is no longer older than them
    (slow#31 cause 2); other causes can still rebuild crates. No index at creation (the index is seeded lazily:
    SPEC §3); the manifest's [land] prepare runs in it. While the zone's landing set (zone_set) is open, every request
    cut in the zone is cut on a merge of the zone with each partner zone's newest commit (§17 step 2), holding the
    partners' paths too, its record taking set_member_keys; a named member's request cut before its set was named gets
    those keys from restamp_set_member instead; another request cut then has none."""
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
    if landing_set and not _published(team, landing_set):
        rec.update(host.set_member_keys(team, landing_set, zone_folder, rec, cfg))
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


def _published(team: Team, landing_set: dict) -> bool:
    """Whether every member zone has published since the set was named. Nothing removes a set on publish, so the
    published log says it; a member's squash lands only with its set, so a member zone's publish after naming is
    the set's."""
    named = host.dt.datetime.fromisoformat(landing_set["named"])
    published = {row["zone"] for row in host.published_rows(team)
                 if host.dt.datetime.fromisoformat(row["time"]) >= named}
    return all(member["zone"] in published for member in landing_set["members"])
