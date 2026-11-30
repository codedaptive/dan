from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The result when ccjin cannot be started or asked: a code ccjin itself does not return, so the G4 row tells it from
# ccjin's own exits (only 0 passes: Orc #20563, ~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md); 127 is the
# shell's "command not found".
_COULD_NOT_START = 127


def ccjin_zit(team: Team, folder: Path, zone: str) -> int | None:
    """G4 for a team that runs ccjin (SPEC-tatertot-stage5 §1, §2 G4): the zone's zone checks run in folder with the
    team's integration env, ccjin's output printed and its exit code returned (only 0 passes, Orc #20563). _run_args
    says which form. None, with `zit <zone>: no zone tests` printed and no ccjin run, when the level has no check
    id: a zone at "." with no jin_checks.zone ids (nothing is checked or called), or a folder zone whose
    `ccjin status --level zone <path> --json` lists no check and no problem. Nothing runs, and the result is 127,
    when folder lacks a root file the repo has (missing_root_files), ccjin is neither on PATH nor in the local bin dir
    (find_tool), or ccjin status answers anything else (not JSON, an "error", a problem); one `could not start`
    line each."""
    args = _run_args(team, zone)
    if args == ["run"]:
        print(f"zit {zone}: no zone tests")
        return None
    lacks = [f"folder too narrow: {folder} lacks {path} that the repo has"
             for path in host.missing_root_files(team, folder)]
    ccjin, places = host.find_tool("ccjin")
    if ccjin is None:
        lacks.append(f"ccjin is not on {places[0]} nor in {places[1]}")
    env = host.team_env(team, "integration")
    if not lacks and args[1] == "--level":
        checks = _zone_checks(ccjin, args[3], folder, env)
        if checks is None:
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


def _run_args(team: Team, zone: str) -> list[str]:
    """ccjin's arguments for the zone's zone checks (SPEC-tatertot-stage5 §1). The path form, `run --level zone
    <path>`, is for a folder zone (a lane whose path is not ".") and for orc (no lane: path ".") on a team whose lanes
    all have their own paths, where the top jin.toml holds the root's checks. Every other zone sits at ".", where any
    path would select every zone's checks, so it names its lane's jin_checks.zone ids, `run <id>...`; with none
    (orc has no lane, so none) it is `run` alone, which G4 never calls: ccjin would select every check."""
    lane = host.lane_rec(team, zone)
    path = lane.get("path") or "."
    if path != "." or (not lane and all((other.get("path") or ".") != "." for other in team.m.get("lanes", []))):
        return ["run", "--level", "zone", path]
    return ["run", *(lane.get("jin_checks", {}).get("zone") or [])]


def _zone_checks(ccjin: str, path: str, folder: Path, env: dict) -> list | str | None:
    """The checks `ccjin status --level zone <path> --json` lists: the list when there are some, None when it lists
    none and names no problem (exit 2, "no check matches"), else the could-not-start line naming its answer. Its exit
    code is not read: it is 6 with checks found and 2 both for no match and for a usage error, so the JSON decides."""
    status = host.subprocess.run([ccjin, "status", "--level", "zone", path, "--json"], cwd=folder, env=env,
                                 capture_output=True, text=True)
    try:
        answer = host.json.loads(status.stdout)
    except ValueError:
        answer = None
    if (isinstance(answer, dict) and "error" not in answer and not answer.get("problems")
            and isinstance(answer.get("checks"), list)):
        return answer["checks"] or None
    return (f"ccjin status --level zone {path} --json answered (exit {status.returncode}): "
            f"{(status.stdout.strip() or status.stderr.strip())[:300]}")
