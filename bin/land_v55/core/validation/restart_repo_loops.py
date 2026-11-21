# restart_repo_loops: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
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
