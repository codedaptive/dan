from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The result when ccjin cannot be started or asked: a code ccjin itself does not return, so the G4 row tells it from
# ccjin's own exits (only 0 passes: Orc #20563, ~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md); 127 is the
# shell's "command not found".
_COULD_NOT_START = 127


def ccjin_zit(team: Team, folder: Path, zone: str) -> int | None:
    """G4 for a team that runs ccjin (SPEC-tatertot-stage5 §1, §2 G4): the zone's zone checks run in folder with the
    team's integration env, ccjin's output printed and its exit code returned (only 0 passes, Orc #20563).
    ccjin_run_args says which form. None, with `zit <zone>: no zone tests` printed and no ccjin run, when the level
    has no check id: a zone named by ids that has no jin_checks.zone ids (nothing is checked or called), or a
    folder zone whose `ccjin status --level zone <path> --json` lists no check and no problem. Nothing runs, and the result is 127,
    when folder lacks a root file the repo has (missing_root_files) or the lane's jin.toml the repo has
    (lane_jin_toml), ccjin is neither on PATH nor in the local bin dir (find_tool), or ccjin status answers with no
    checks list, not JSON or with an "error" (ccjin_has_checks); one
    `could not start` line each. A status answer that lists a problem runs ccjin as usual, which exits 2 on it."""
    args = host.ccjin_run_args(team, zone, "zone")
    if args == ["run"]:
        print(f"zit {zone}: no zone tests")
        return None
    lacks = [f"folder too narrow: {folder} lacks {path} that the repo has"
             for path in host.missing_root_files(team, folder)]
    lacks += [f"folder too narrow: {folder} lacks {p} that the repo has"
              for p in host.lane_jin_toml(host.lane_rec(team, zone).get("path"), host.runs_ccjin(team))
              if (team.repo / p).exists() and not (folder / p).exists()]
    ccjin, places = host.find_tool("ccjin")
    if ccjin is None:
        lacks.append(f"ccjin is not on {places[0]} nor in {places[1]}")
    env = host.team_env(team, "integration")
    if not lacks and args[1] == "--level":
        checks = host.ccjin_has_checks(ccjin, "zone", args[3], folder, env)
        if checks is False:
            print(f"zit {zone}: no zone tests")
            return None
        if isinstance(checks, str):
            lacks.append(checks)
    for line in lacks:
        print(f"zit {zone}: could not start: {line}")
    if lacks:
        return _COULD_NOT_START
    run = host.subprocess.run([ccjin, *args], cwd=folder, env=env, stdout=host.subprocess.PIPE,
                              stderr=host.subprocess.STDOUT, text=True)
    print(run.stdout, end="")
    return run.returncode

