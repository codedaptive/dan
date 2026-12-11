from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_ccwuji_repo(team: Team) -> bool:
    """Set the repository up for ccwuji once; the marker ccwuji-setup.json, written once setup_repo returns, marks it
    done while the repository's .git (a folder, or a worktree's file) is still there. The setup is told whether the
    team runs ccjin (runs_ccjin), which picks the evidence a publish may prove itself with (ccjin-proven, else
    g7-passed); the integration team; the root files as root_file_paths gives them (a glob as its matches); each
    zone's folder paths, read at the base, less those (only listed paths are removed: a zone's "scripts/x" stays when
    "scripts" is a root file; orc's is ".", any other zone's is built from its own paths, so on a ccjin team it also
    holds its lane's <path>/jin.toml when the zone's base tree tracks it); and the build-output folders that exist in
    the repository, relative to it, since ccwuji stores each verbatim and every ccwuji folder is its own worktree.
    Once setup_repo returns, the setup unsets codeteam's config hook (hook.codeteam-land.event and .command) so
    Wuji's guard is the one guard (SPEC v5.5 §11 step 4), leaving the guard script file; an unset key (git exits 5)
    is fine, and any other failure stops the setup naming the key, with no marker. The spec puts this before the
    /.test-record* exclude, which setup_repo writes; the two do not depend on each other.
    Returns True when it set the repository up, False when the marker answered."""
    marker = team.dir / "ccwuji-setup.json"
    if marker.exists() and (team.repo / host.codeteam_jj.STATE_FOLDER["ccwuji"]).exists():   # .git may be a file
        return False
    base = team.m.get("base", "main")
    ccjin = host.runs_ccjin(team)
    root_files = host.root_file_paths(team)
    host.codeteam_jj.setup_repo(
        team.repo, base=base, integration=team.integration,
        zones={zone: [p for p in host.zone_folder_paths(team, zone, None if zone == "orc" else team.zones[zone],
                                                        at=base)
                      if p not in root_files]
               for zone in host.v55_zones(team)},
        root_files=root_files,
        build_dirs=[p.relative_to(host.Path(team.repo)).as_posix() for p in host.codeteam_tm.build_dirs(team.repo)],
        runs_ccjin=ccjin)
    for key in ("hook.codeteam-land.event", "hook.codeteam-land.command"):
        if host.git(team.repo, "config", "--local", "--unset", key, check=False).returncode not in (0, 5):
            host.die(f"setup: git config --unset {key} failed in {team.repo}; Wuji's guard is not the one guard")
    host.save_record(marker, {"time": host.now()})
    return True
