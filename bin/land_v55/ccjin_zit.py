from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The result when ccjin cannot be started or asked: a code ccjin itself does not return, so the G4 row tells it from
# ccjin's own exits (only 0 passes: Orc #20563, ~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md); 127 is the
# shell's "command not found".
_COULD_NOT_START = 127


def ccjin_zit(team: Team, folder: Path, zone: str) -> int | None:
    """G4 for a team that runs ccjin (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): the zone's own
    zone checks run in folder by id, `ccjin run <id>...`, with the team's integration env; ccjin's output is printed
    and its exit code returned (only 0 passes, Orc #20563). A zone named by ids (own_checks_scope None) runs its
    jin_checks.zone ids (ccjin_run_args); a folder zone runs the zone-level checks of the jin.toml files in its own
    folder, leaving out the folders of the zones nested in it (own_check_ids). None, with `zit <zone>: no zone tests`
    printed and no ccjin run, when the zone has no such id. Nothing runs, and the result is 127, when folder lacks a
    root file the repo has (missing_root_files) or the lane's jin.toml the repo has (lane_jin_toml), a check file
    cannot be read or parsed, or ccjin is neither on PATH nor in the local bin dir (find_tool); one `could not start`
    line each. A run that exits neither 0 nor 1 (a problem, or no test found) also prints a `could not start` line
    naming the exit (SPEC-build-job-exit §3 item 4), and its exit code is returned as it is."""
    args, lacks = _args(team, folder, zone)
    if args == ["run"]:
        print(f"zit {zone}: no zone tests")
        return None
    ccjin, places = host.find_tool("ccjin")
    if ccjin is None:
        lacks.append(f"ccjin is not on {places[0]} nor in {places[1]}")
    for line in lacks:
        print(f"zit {zone}: could not start: {line}")
    if lacks:
        return _COULD_NOT_START
    run = host.subprocess.run([ccjin, *args], cwd=folder, env=host.team_env(team, "integration"),
                              stdout=host.subprocess.PIPE, stderr=host.subprocess.STDOUT, text=True)
    print(run.stdout, end="")
    if run.returncode not in (0, 1):
        print(f"zit {zone}: could not start: ccjin {' '.join(args)} exited {run.returncode}")
    return run.returncode


def _args(team: Team, folder: Path, zone: str) -> tuple[list[str] | None, list[str]]:
    """ccjin's run arguments for the zone and the could-not-start lines found before ccjin is looked for. The folder's
    missing files are found before its check files are read, so a folder too narrow to hold the lane's jin.toml is
    not read as one with no zone tests. A zone named by ids with none gives ["run"] and nothing is checked; args is
    None when a folder zone's check files were not read (a line in lacks says why)."""
    scope = host.own_checks_scope(team, zone)
    args = host.ccjin_run_args(team, zone, "zone") if scope is None else None
    if args == ["run"]:
        return args, []
    lacks = [f"folder too narrow: {folder} lacks {path} that the repo has"
             for path in host.missing_root_files(team, folder)]
    path = host.lane_rec(team, zone).get("path") if scope is None else scope[0]
    lacks += [f"folder too narrow: {folder} lacks {p} that the repo has"
              for p in host.lane_jin_toml(path, host.runs_ccjin(team))
              if (team.repo / p).exists() and not (folder / p).exists()]
    if args is None and not lacks:
        try:
            args = ["run", *host.own_check_ids(folder, *scope, "zone")]
        except ValueError as error:
            lacks.append(f"check file {error}")
    return args, lacks
