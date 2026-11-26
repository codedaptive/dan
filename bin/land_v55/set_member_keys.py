from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_member_keys(team: Team, landing_set: dict, zone_folder: Path, rec: dict, cfg: Path) -> dict:
    """The record keys of a request in a landing set's zone (wo_cut_folder's while the set is open, restamp_set_member's
    for a request in a member zone): the set's name, its partners, the merge's parents (the zone's newest commit,
    then each partner zone's, each partner's zone folder and bookmark ensured first) and the paths widened with each
    partner's zone folder paths. The parents are read from jj, whose bookmarks a join in another folder moves, and with
    --ignore-working-copy, so the zone folder, which may be running its ZITs, is never snapshotted."""
    partners = landing_set["partners"]
    for partner in partners:
        host.ensure_zone_folder(team, partner, cfg)
    paths = [*rec["paths"], *(p for partner in partners for p in host.zone_folder_paths(team, partner))]
    return {"v55_set": landing_set["name"], "partners": partners, "paths": list(dict.fromkeys(paths)),
            "merge_parents": [host.codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", bookmark,
                                                    "-T", "commit_id"], zone_folder, cfg, None).stdout
                              for bookmark in (rec["bookmark"], *(f"zone/{p}" for p in partners))]}
