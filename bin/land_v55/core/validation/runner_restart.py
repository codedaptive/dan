# runner_restart: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_runner_jobs.LABEL_PREFIX this file uses.
import codeteam_runner_jobs


def runner_restart(team: Team, command: str, job: tuple[float, Callable[[], str]] | None = None) -> bool:
    """At a whole-stage boundary, consume a request and let launchd's KeepAlive load the new program. The line goes to
    the runner's own log (<land>/<command>.log), not to the orchestrator: a routine restart asks nothing of it, and
    the watchdog reports a runner that does not come back (Orc-Mortar #4097, D398: three NOTEs to every team for each
    move of codeteam's main, labelled with the team's base as if its own main had moved)."""
    path = team.dir / "restart" / f"{command}.json"
    if not path.exists():
        return False
    request = json.loads(path.read_text())
    waited = job[1]() if job is not None and job[0] < request["requested_ts"] else "it had no job running"
    runner = {"queue-run": "land", "recheck-run": "recheck", "validate-run": "validate"}[command]
    print(f"{now()} restarting {codeteam_runner_jobs.LABEL_PREFIX}.codeteam-{runner}.{team.manifest.stem}: "
          f"codeteam's landing tool changed (codeteam {request['tip'][:10]}); waited for: {waited}", flush=True)
    path.unlink()
    return True
