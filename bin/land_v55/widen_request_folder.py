from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def widen_request_folder(team: Team, rec: dict, cfg: Path) -> tuple[str, ...]:
    """Add to a v5.5 request folder the paths its zone's folder paths now give for the record's own paths (its zone's
    owned test paths, its deps' paths, the root files and the conftest.py files above them; an orc whole-tree folder
    stays whole), read at the folder's own working-copy commit (<workspace>@, without a snapshot; under history "mr", on team.repo's
    disk), and the generated files its changed inputs give
    (generated_targets), and return those added. A request folder is never widened past its
    recorded paths except for its zone's owned test paths, root_files and deps entries added since its cut, the
    conftest.py files above its paths, the repo-local files its tests load (loaded_test_files) and those generated
    files. When the paths differ from the record's, the record takes them once the widen has
    returned (uncommitted reads rec["paths"]); a failed widen saves nothing."""
    target = list(dict.fromkeys([*host.zone_folder_paths(team, rec["zone"], rec["paths"],
                                                           at=f"{rec['workspace']}@"),
                                 *host.generated_targets(team, rec)]))
    added = host.codeteam_jj.widen_folder(rec["tree"], target, config=cfg)
    if target != rec["paths"]:
        rec["paths"] = target
        team.save_wo(rec)
    return added
