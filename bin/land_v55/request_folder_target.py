from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def request_folder_target(team: Team, rec: dict) -> list[str]:
    """The paths a v5.5 request folder should hold for the record's own paths, in order, each once. The own paths are
    the record's cut_paths (the zone's owns when it is None; orc has none) and its paths; a record without cut_paths
    gives its paths alone. zone_folder_paths adds to them its zone's owned test paths, its deps' paths, the root files,
    the conftest.py files above them and the repo-local files its tests load (loaded_test_files), with globs expanded,
    so a file matching them that joined since the cut is in the list; an orc whole-tree folder stays whole. It reads at
    the folder's own working-copy commit (<workspace>@, without a snapshot; under history "ccwuji", the folder's HEAD
    commit). Then come the files on the folder's disk that a glob of the own paths or of the zone's owned test entries
    matches and git does not ignore (working_copy_matches: jj tracks no file outside the sparse set, so a file made
    there is in no commit's list; none for a record with no tree on disk or under history "ccwuji"), and the generated
    files its changed inputs give (generated_targets), and last the files the zone's ccjin unit and zone checks cover at
    the tips of the zone and its set partners (covered_check_files, asked in the record's zone_folder; none for a record
    without one), which the cut put in."""
    own = rec["paths"]
    if "cut_paths" in rec:
        cut = team.zones.get(rec["zone"], []) if rec["cut_paths"] is None else rec["cut_paths"]
        own = list(dict.fromkeys([*cut, *own]))
    covered = host.covered_check_files(team, rec["zone"], host.Path(rec["zone_folder"]),
                                       [rec["zone"], *rec.get("partners", [])]) if "zone_folder" in rec else []
    at = (host.git(rec["tree"], "rev-parse", "HEAD").stdout.strip() if host.codeteam_jj.history() == "ccwuji"
          else f"{rec['workspace']}@")
    return list(dict.fromkeys([*host.zone_folder_paths(team, rec["zone"], own, at=at),
                               *host.working_copy_matches(team, rec, own), *host.generated_targets(team, rec),
                               *covered]))
