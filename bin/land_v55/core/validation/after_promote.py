# after_promote: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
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
