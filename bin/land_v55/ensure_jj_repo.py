from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_jj_repo(team: Team, cfg: Path) -> None:
    """Set the repository up for the team's history once; a marker marks it done, while the history's state folder
    (.jj, or .git under ccwuji) is still there. The marker is jj-setup.json under jj and ccwuji-setup.json under ccwuji,
    written once setup_repo returns: nothing in land removes jj-setup.json, so a team switched from jj still has it, and
    under ccwuji that file is neither read nor written. Both histories are told whether the team runs ccjin
    (runs_ccjin), which under ccwuji picks the evidence a publish may prove itself with (ccjin-proven, else g7-passed).
    Under ccwuji the setup is also given the integration team; the root files as root_file_paths gives them (a glob as
    its matches); each zone's folder paths, read at the base, less those (only listed paths are removed: a zone's
    "scripts/x" stays when "scripts" is a root file; orc's is ".", any other zone's is built from its own paths, so on
    a ccjin team it also holds its lane's <path>/jin.toml when the zone's base tree tracks it); and the build-output
    folders that exist in the repository, relative to it, since ccwuji stores each verbatim and every ccwuji folder
    is its own worktree.
    Under ccwuji, once setup_repo returns, the setup unsets codeteam's config hook (hook.codeteam-land.event and
    .command) so Wuji's guard is the one guard (SPEC v5.5 §11 step 4), leaving the guard script file; an unset key (git
    exits 5) is fine, and any other failure stops the setup naming the key, with no marker. The spec puts this before
    the /.test-record* exclude, which setup_repo writes; the two do not depend on each other. Then, before the marker,
    ccwuji_folders replaces the team's jj zone and
    integration folders; its JjError naming a folder with an unsaved edit stops the setup with no marker written."""
    history = host.codeteam_jj.history()
    marker = team.dir / ("ccwuji-setup.json" if history == "ccwuji" else "jj-setup.json")
    if marker.exists() and (team.repo / host.codeteam_jj.STATE_FOLDER[history]).is_dir():
        return
    base = team.m.get("base", "main")
    ccjin = host.runs_ccjin(team)
    if history == "ccwuji":
        root_files = host.root_file_paths(team)
        host.codeteam_jj.setup_repo(
            team.repo, config=cfg, base=base, integration=team.integration,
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
        host.ccwuji_folders(team, cfg)
    else:
        host.codeteam_jj.setup_repo(team.repo, config=cfg, base=base, runs_ccjin=ccjin)
    host.save_record(marker, {"time": host.now()})
