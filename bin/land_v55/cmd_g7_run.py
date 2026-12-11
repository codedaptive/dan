"""cmd_g7_run: G7's steps of the waiting landing, run in the integration folder (side by side, one after another
on a ccjin team)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

PASSED, FAILED = 0, 3


def cmd_g7_run(team: Team, a: object) -> None:
    """Run the waiting landing's G7 steps (its record's "g7" list of {"step", "command"}) through step_results in
    team.root / INTEGRATION_FOLDER, with the integration group's team_env: concurrently, except on a team that runs
    ccjin now (runs_ccjin), where they run one after another in the record's order, the check slot's compile step
    first (g7_commands puts it there), and every step still runs. On a ccjin team the compile step
    and `ccjin run` race for cargo's package-cache lock under CARGO_HOME, and ccjin's checks, waiting silent on
    that lock, would trip ccjin's hang rule. Print
    each step as it ends: a passed or skipped step's step_lines; a failed step's (step_failed) outcome line, then every
    line of its output prefixed "  | ", since a check step's error <path>:<line> findings, which land-verdict fail
    --failure needs, can sit before the last 30 lines step_lines prints. Each command is run as recorded: it already
    exports GROUP=integration in its own subshell, and its make zone-test-one submits to the build queue.

    Around the steps, SPEC v5.5 §8 step 3's ccjin rules: before they run, fresh_failed_receipts runs fresh each ccjin
    step's checks whose receipts record failed, broken, or flaky where it does not count, so the steps are answered
    by fresh receipts, not a failed one (a proven receipt still answers; where `ccjin status` cannot be read nothing
    runs fresh); after, rerun_flaky runs once more,
    fresh, the flaky checks of each failed ccjin step, and a step whose checks are then all proven counts as passed.

    On a team that runs ccjin now (runs_ccjin), the steps are worked out again before they run (g7_steps) and saved
    in the record, with its "g7_no_checks" when the landing reaches paths, so a landing that waited across the team's
    move to ccjin runs ccjin's steps, not the zone-tool ones saved when it landed, and land-verdict commits G7's
    receipts; a record marked "g7_check_again" (fail_batch's failed check steps, run once more) keeps its steps. Any
    other team runs the saved steps.

    No landing record: die "g7-run: no landing waits for a verdict". No steps: print "g7-run: no G7 steps wait" and
    exit 0. Otherwise, on every team, the record is marked "g7_started" (now) and saved before any step runs, so
    back-out refuses it from then on (SPEC v5.5 §11). The read, that rework and the save hold the landing lock, which
    land-verdict, land-change and back-out take to rewrite the same record. Once the steps end, the names of the failed steps are saved on the waiting record as
    "g7_failed", and what each failed step failed (g7_test_failures: by ccjin check and test, or the whole step) as
    "g7_failures" (_record_failed, under the lock, keeping "g7_started"; both [] when no step failed), the last line is "g7-run: <p> of <n>
    steps passed" (p counts PASS steps only: a skipped step proves nothing), and the exit is 3 when a step failed, 0
    otherwise. The steps run with
    no landing lock held: they run for tens of minutes, and the verdict takes the lock itself. The folder is never
    made here (integration_folder would make it, under the lock): the landing that waits made it."""
    host.require_v55("g7-run", team)
    rec = _landing(team)
    steps = [(s["step"], s["command"]) for s in rec.get("g7", [])]
    if not steps:
        print("g7-run: no G7 steps wait")
        host.sys.exit(PASSED)
    folder = team.root / host.INTEGRATION_FOLDER
    host.fresh_failed_receipts(team, folder, steps)
    results = host.rerun_flaky(team, folder, steps, host.step_results(
        folder, steps, host.team_env(team, "integration"), concurrent=not host.runs_ccjin(team),
        on_result=_print_result, keep_text=True))
    failed = [(name, command) for (name, command), r in zip(steps, results) if host.step_failed(r["outcome"])]
    failures = [entry for name, command in failed for entry in host.g7_test_failures(team, folder, name, command)]
    _record_failed(team, rec, [name for name, _ in failed], failures)
    passed = sum(r["outcome"] == "PASS" for r in results)
    print(f"g7-run: {passed} of {len(results)} steps passed", flush=True)
    host.sys.exit(FAILED if failed else PASSED)


def _landing(team: Team) -> dict:
    """The waiting landing's record, read under the landing lock: on a ccjin team, with its G7 steps worked out again,
    except on a record marked "g7_check_again", whose steps are the failed check steps fail_batch chose to run again;
    and, when it has steps, marked "g7_started" (now), which back-out reads to refuse (SPEC v5.5 §11). The record is
    saved when either changed it, before any step runs."""
    with host.Lock(team):
        rec = _read(team)
        reworked = host.runs_ccjin(team) and not rec.get("g7_check_again")
        if reworked:
            host.g7_steps(team, team.root / host.INTEGRATION_FOLDER, rec)
        if rec.get("g7"):
            rec["g7_started"] = host.now()
        if reworked or rec.get("g7"):
            host.save_record(team.dir / host.LANDING_FILE, rec)
    return rec


def _record_failed(team: Team, ran: dict, failed: list[str], failures: list[dict]) -> None:
    """Save the names of the failed steps as the waiting record's "g7_failed" ([] when none failed), which
    land-verdict reads (fail_batch on a fail, _check_rerun on a pass), and their failure entries beside it as
    "g7_failures" ([] when none failed); re-read under the landing lock, as the steps ran without it. No landing
    waits any more, or another one (a different "time") waits in its place: nothing is saved."""
    path = team.dir / host.LANDING_FILE
    with host.Lock(team):
        if not path.is_file():
            return
        rec = host.json.loads(path.read_text())
        if rec.get("time") != ran.get("time"):
            return
        rec["g7_failed"] = failed
        rec["g7_failures"] = failures
        host.save_record(path, rec)


def _read(team: Team) -> dict:
    path = team.dir / host.LANDING_FILE
    if not path.is_file():
        host.die("g7-run: no landing waits for a verdict")
    return host.json.loads(path.read_text())


def _print_result(result: dict) -> None:
    """Print one finished step's lines at once, so a long run shows each step as it ends: a failed step with its
    whole output (result["text"], kept by keep_text), not step_lines' last 30 lines."""
    lines = host.step_lines(result)
    if host.step_failed(result["outcome"]):
        lines = lines[:1] + [f"  | {line}" for line in result["text"].splitlines()]
    for line in lines:
        print(line, flush=True)
