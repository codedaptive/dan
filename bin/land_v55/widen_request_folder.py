from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def widen_request_folder(team: Team, rec: dict, cfg: Path) -> tuple[str, ...]:
    """Add to a v5.5 request folder the paths its zone's folder paths now give for the record's own paths, and return
    those added. The own paths are the record's cut_paths (the zone's owns when it is None; orc has none) and its
    paths; a record without cut_paths gives its paths alone. zone_folder_paths adds to them its zone's owned test
    paths, its deps' paths, the root files, the conftest.py files above them and the repo-local files its tests load
    (loaded_test_files), with globs expanded, so a file matching them that joined since the cut is added; an orc
    whole-tree folder stays whole. It reads at the folder's own working-copy commit (<workspace>@, without a snapshot;
    under history "mr", on team.repo's disk), and adds the files on the folder's disk that a glob of the own paths or
    of the zone's owned test entries matches and git does not ignore (working_copy_matches: jj tracks no file outside
    the sparse set, so a file made there is in no commit's list; none for a record with no tree on disk or under
    history "mr"), and the generated files its changed inputs give (generated_targets). When the paths differ from the
    record's, the record takes them once the widen has returned (uncommitted reads rec["paths"]); a failed widen saves
    nothing."""
    own = rec["paths"]
    if "cut_paths" in rec:
        cut = team.zones.get(rec["zone"], []) if rec["cut_paths"] is None else rec["cut_paths"]
        own = list(dict.fromkeys([*cut, *own]))
    target = list(dict.fromkeys([*host.zone_folder_paths(team, rec["zone"], own, at=f"{rec['workspace']}@"),
                                 *host.working_copy_matches(team, rec, own), *host.generated_targets(team, rec)]))
    added = host.codeteam_jj.widen_folder(rec["tree"], target, config=cfg)
    if target != rec["paths"]:
        rec["paths"] = target
        team.save_wo(rec)
    return added
