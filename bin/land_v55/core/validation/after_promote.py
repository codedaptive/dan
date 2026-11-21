# after_promote: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_program_modules.program_modules this file uses.
import codeteam_program_modules


def restart_repo_loops(team: Team, tip: str) -> None:
    """Restart every codeteam2 loop that runs team.repo's codeteam2, wherever its manifest lives (D544). The base has
    already moved: a failed process listing is a NOTE, never raised past the promote."""
    program = team.repo / "v2" / "bin" / "codeteam2"
    try:
        processes = loop_processes(program)
    except (subprocess.CalledProcessError, OSError) as ex:
        promote_note(team, f"codeteam2 loops not restarted at {tip[:10]}: listing the processes with ps failed: {ex}")
        return
    if not processes:
        # None found could mean the listing missed running loops; ask for a manual check.
        promote_note(team, f"codeteam2 loops not restarted at {tip[:10]}: ps listed no codeteam2 run loop of "
                           f"{program}; check the loops and restart them by hand")
        return
    teams = [target for target in (manifest_team(team, manifest, tip) for manifest in sorted(processes)) if target]
    restart_loops(teams, tip, processes, program)


def refresh_team_lanes(team: Team, files: list[str], tip: str) -> None:
    """A changed manifest in this checkout's teams/ refreshes its team's team.json lanes, which the zone guard reads
    (Q-live-walls, D492). The base has moved, so each failure, an import one too, is a NOTE."""
    try:
        import codeteam_refresh_lanes
        messages = codeteam_refresh_lanes.refresh_lanes(team.repo, files, sorted((HERE.parent / "teams").glob("*.toml")),
                                                        HERE / "codeteam")
    except Exception as ex:
        messages = [f"team.json lanes not refreshed at {tip[:10]}: {type(ex).__name__}: {ex}"]
    for msg in messages:
        promote_note(team, msg)


def after_promote(team: Team, old: str, new: str) -> None:
    """Restart what runs the programs a promote changed. Only a checkout of codeteam's tools has any: this one, or a
    fork whose runners and loops other teams run (codeteam-jj's: D413, Orc-Codeteam-jj #4589, D544), so a product's
    promote does nothing here. The runners and loops are found by the program they run, wherever their manifests
    live. Lanes and the build queue are this checkout's own: a fork's promote leaves them to the fork."""
    if not (team.repo / "bin" / "codeteam-land").is_file():
        return
    files = out(team.repo, "diff", "--name-only", old, new).splitlines()
    if own_checkout(team):
        refresh_team_lanes(team, files, new)
    targets = restart_targets(files, team.repo)
    if targets["runners"]:
        request_runner_restarts(team, new)
    if targets["loops"]:
        restart_repo_loops(team, new)
    if targets["buildq"] and own_checkout(team):
        runs = codeteam_program_modules.program_modules(team.repo, "bin/codeteam-buildq")
        request_buildq_restart(buildq_dir(), new,
                               [path for path in files if path in runs or path.startswith("bin/buildq/")])
