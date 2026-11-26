from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_folder_widen(team, a):
    """Widen the work order's request folder to its zone's current root_files and deps entries, the conftest.py files
    above its paths, the repo-local files its tests load (loaded_test_files) and the generated files its changed
    inputs give ([land] generated), printing the paths added.
    zone-tool runs it before each check and test submit in a jj folder, except under the landing gate or inside a build
    job (share/codeteam_jj_widen_request.py), so a request folder cut earlier gains them before
    ZONE_CHECK_CMD or its tests run. A no-op for anything that is not this team's v5.5 request folder at --tree. No
    lock: the request folder is its lead's own, and widen_folder only adds."""
    if not team.v55 or not team.wo_file(a.wo).exists():
        return
    rec = team.wo(a.wo)
    if "workspace" not in rec or host.Path(rec["tree"]).resolve() != host.Path(a.tree).resolve():
        return
    # Outside jj_failures: a ValueError from writing the config (an empty base) is not a folder-widen failure.
    cfg = host.jj_config(team)
    with host.jj_failures(f"folder-widen {a.wo}"):
        added = host.widen_request_folder(team, rec, cfg)
    if added:
        print(f"{a.wo}: folder widened: {', '.join(added)}")
