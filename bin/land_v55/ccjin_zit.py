from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The result when ccjin cannot be started or asked: a code ccjin itself does not return, so the G4 row tells it from
# ccjin's own exits (only 0 passes: Orc #20563, ~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md); 127 is the
# shell's "command not found".
_COULD_NOT_START = 127
# The result when the zone selects no zone check yet holds an integration test file: zone-tool's "no check to run"
# exit, so the G4 row's "ccjin" reads as it would for zone-tool (SPEC-tatertot-stage5 §2 G4, "Holds an integration
# test file").
_NO_CHECK = 8


def ccjin_zit(team: Team, folder: Path, zone: str, fresh: bool = False) -> int | None:
    """G4 for a team that runs ccjin (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): the zone's own
    zone checks run in folder by id, `ccjin run <id>...`, with the team's integration env; ccjin's output is printed
    and its exit code returned (only 0 passes, Orc #20563). A zone named by ids (own_checks_scope None) runs its
    jin_checks.zone ids, orc its orchestrator_jin_checks.zone ids (ccjin_run_args); a folder zone runs the zone-level
    checks of the jin.toml files in its own folder, leaving out the folders of the zones nested in it (own_check_ids).
    A zone with no such id runs no ccjin (_no_zone_check): None, with `zit <zone>: no zone integration tests` printed,
    when the tested tree holds none of its integration test files, else 8 with a FAIL line naming the first. Nothing
    runs, and the result is 127, when folder lacks a root file the repo has (missing_root_files) or the lane's jin.toml
    the repo has (lane_jin_toml), a check file cannot be read or parsed, or ccjin is neither on PATH nor in the local
    bin dir (find_tool); one `could not start` line each. A run that exits neither 0 nor 1 (a problem, or no test
    found) also prints a `could not start` line naming the exit (SPEC-build-job-exit §3 item 4), and its exit code is
    returned as it is. Before the run, the checks whose last receipt failed, is broken, or is flaky where flaky does
    not count for them run fresh (`ccjin run --fresh <id>...`, fresh_failed_receipts, SPEC v5.5 §8 step 3 rule 2);
    with fresh, every check whose last receipt is anything but proven runs fresh, a counted flaky included (§6 step
    2). The run itself is always `ccjin run <id>...`, answered by the fresh receipts and the proven ones, and by a
    failed one only without fresh when `ccjin status` cannot be read (nothing runs fresh then); the output printed
    and the exit returned are the run's."""
    args, lacks = _args(team, folder, zone)
    if args == ["run"]:
        return _no_zone_check(team, folder, zone)
    ccjin, places = host.find_tool("ccjin")
    if ccjin is None:
        lacks.append(f"ccjin is not on {places[0]} nor in {places[1]}")
    for line in lacks:
        print(f"zit {zone}: could not start: {line}")
    if lacks:
        return _COULD_NOT_START
    host.fresh_failed_receipts(team, folder, [("G4", host.shlex.join([ccjin, *args]))], not_proven=fresh)
    run = host.subprocess.run([ccjin, *args], cwd=folder, env=host.team_env(team, "integration"),
                              stdout=host.subprocess.PIPE, stderr=host.subprocess.STDOUT, text=True)
    print(run.stdout, end="")
    if run.returncode not in (0, 1):
        print(f"zit {zone}: could not start: ccjin {' '.join(args)} exited {run.returncode}")
    return run.returncode


def _no_zone_check(team: Team, folder: Path, zone: str) -> int | None:
    """G4 for a zone that selects no zone check, read from the zone's integration test files in the tested tree
    (folder's @, zone_integration_tests): none, `no zone integration tests` and None; one or more, a FAIL line naming
    the first in path order and 8."""
    tests = host.zone_integration_tests(team, zone, host.tree_files(team, folder))
    if not tests:
        print(f"zit {zone}: no zone integration tests")
        return None
    print(f"zit {zone}: FAIL: holds test file {tests[0]} and selects no zone check; the zone needs a zone check for "
          f"its tests")
    return _NO_CHECK


def _args(team: Team, folder: Path, zone: str) -> tuple[list[str] | None, list[str]]:
    """ccjin's run arguments for the zone and the could-not-start lines found before ccjin is looked for. The folder's
    missing files are found before its check files are read, so a folder too narrow to hold the lane's jin.toml is
    not read as one with no zone integration tests. A zone named by ids with none gives ["run"] and nothing is
    checked; args is None when a folder zone's check files were not read (a line in lacks says why)."""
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
