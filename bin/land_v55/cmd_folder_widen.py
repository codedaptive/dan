from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_folder_widen(team, a):
    """Widen the work order's request folder to the files its cut's paths (the zone's owns, for a whole-zone cut) and
    its zone's owned test paths now match, its zone's current root_files and deps entries, the conftest.py files above
    its paths, the repo-local files its tests load (loaded_test_files), the files on the folder's disk that a glob of
    its own paths or owned test paths matches and git does not ignore (working_copy_matches), the generated files its
    changed inputs give ([land] generated) and the files its zone's ccjin unit and zone checks cover
    (covered_check_files); under history "ccwuji", a zone_folder_paths path its HEAD commit lacks is left out;
    printing the paths added, or, when it adds none, how many paths it checked.
    zone-tool runs it before each check and test submit in a jj folder, except under the landing gate or inside a build
    job (share/codeteam_jj_widen_request.py), so a request folder cut earlier gains them before
    ZONE_CHECK_CMD or its tests run. That runs it for zone and other jj folders too, so it returns quietly for a team
    that is not v5.5 or a work order with no file; it exits 2 when the record has no request folder or --tree is not
    it. No land lock: the request folder is its lead's own, and widen_folder only adds; a busy ccwuji folders lock is
    waited for (widen_request_folder).
    With --check it writes nothing to the request folder or its record (no widen, no record save): it lists the paths
    of request_folder_target that the folder's sparse set lacks, stripped and ordered as widen_folder compares them
    (a sparse set holding "." is a whole-tree folder and lacks nothing), and exits 0 when none is missing, 1 when
    some are, 2 on the argument refusals above and 3 when it could not check
    (a jj failure, a ValueError or an OSError, writing the jj config included)."""
    if not team.v55 or not team.wo_file(a.wo).exists():
        return
    rec = team.wo(a.wo)
    # Exit 2, codeteam-land's argument error: the caller named a folder this work order does not own.
    if "workspace" not in rec:
        host.die(f"folder-widen {a.wo}: {a.wo} has no request folder: --tree {a.tree}, recorded tree "
                 f"{rec.get('tree', 'none')}", 2)
    if host.Path(rec["tree"]).resolve() != host.Path(a.tree).resolve():
        host.die(f"folder-widen {a.wo}: --tree {a.tree} is not {a.wo}'s request folder {rec['tree']}", 2)
    if a.check:
        return _check(team, rec, a.wo)
    # Outside jj_failures: a ValueError from writing the config (an empty base) is not a folder-widen failure.
    cfg = host.jj_config(team)
    with host.jj_failures(f"folder-widen {a.wo}"):
        added = host.widen_request_folder(team, rec, cfg)
    if added:
        print(f"{a.wo}: folder widened: {', '.join(added)}")
    else:
        print(f"{a.wo}: nothing to widen: checked {len(rec['paths'])} paths "
              "(own, owned tests, root_files, deps, conftests, loaded test files, generated, check covers)")


def _check(team, rec, wo):
    # Exit 3, not jj_failures' 1: under --check, 1 means paths are missing, so a config, target or sparse failure
    # must not exit 1.
    try:
        cfg = host.jj_config(team)
        target = host.request_folder_target(team, rec)
        have = set(host.codeteam_jj.sparse_list(rec["tree"], config=cfg))
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        host.die(f"folder-widen {wo}: {e}", 3)
    # The same stripping and order as widen_folder's missing-path comparison; no version gate and no `ccwuji folder
    # refresh`, which widen_folder may run first.
    # A sparse set holding "." is a whole-tree folder (ccwuji): it already has every path.
    missing = [] if "." in have else [p for p in (path.strip().rstrip("/") for path in target) if p not in have]
    if missing:
        print(f"{wo}: paths missing: {', '.join(missing)}")
        raise SystemExit(1)
    print(f"{wo}: nothing missing: checked {len(target)} paths")
