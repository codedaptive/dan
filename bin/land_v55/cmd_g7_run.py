"""cmd_g7_run: G7's stored steps of the waiting landing, run side by side in the integration folder."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

PASSED, FAILED = 0, 3


def cmd_g7_run(team: Team, a: object) -> None:
    """Run the waiting landing's G7 steps (its record's "g7" list of {"step", "command"}) concurrently through
    step_results in team.root / INTEGRATION_FOLDER, with the integration group's team_env, and print each step as it
    ends: a "PASS" step's step_lines; any other step's outcome line, then every line of its output prefixed "  | ",
    since a check step's <path>:<line> findings, all of which land-verdict fail --failure needs, can sit before the
    last 30 lines step_lines prints. Each command is run as stored: it already exports GROUP=integration in its own subshell,
    and its make zone-test-one submits to the build queue.

    No landing record: die "g7-run: no landing waits for a verdict". No steps: print "g7-run: no G7 steps wait" and
    exit 0. Otherwise the last line is "g7-run: <p> of <n> steps passed", and the exit is 0 when every step's outcome
    is "PASS", 3 otherwise. No landing lock is held: the steps run for tens of minutes, and the verdict takes the lock itself.
    The folder is never made here (integration_folder would make it, under the lock): the landing that waits made it."""
    host.require_v55("g7-run", team)
    path = team.dir / host.LANDING_FILE
    if not path.is_file():
        host.die("g7-run: no landing waits for a verdict")
    steps = [(s["step"], s["command"]) for s in host.json.loads(path.read_text()).get("g7", [])]
    if not steps:
        print("g7-run: no G7 steps wait")
        host.sys.exit(PASSED)
    results = host.step_results(team.root / host.INTEGRATION_FOLDER, steps, host.team_env(team, "integration"),
                                concurrent=True, on_result=_print_result, keep_text=True)
    passed = sum(r["outcome"] == "PASS" for r in results)
    print(f"g7-run: {passed} of {len(results)} steps passed", flush=True)
    host.sys.exit(PASSED if passed == len(results) else FAILED)


def _print_result(result: dict) -> None:
    """Print one finished step's lines at once, so a long run shows each step as it ends: a step that did not
    pass with its whole output (result["text"], kept by keep_text), not step_lines' last 30 lines."""
    lines = host.step_lines(result)
    if result["outcome"] != "PASS":
        lines = lines[:1] + [f"  | {line}" for line in result["text"].splitlines()]
    for line in lines:
        print(line, flush=True)
