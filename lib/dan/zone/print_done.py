"""Print a done job's log, its queue and run times, then its summary line."""
import json
import sys
from pathlib import Path

from dan.timefmt.floor_tenths import floor_tenths


def _read_record(path: str | Path | None, *, ports) -> dict:
    """The record at path as parsed JSON; {} when path is None (a slot job, or a fallback job whose settle failed) or
    the record is missing or unreadable."""
    if path is None:
        return {}
    try:
        return json.loads(ports.files.read_text(Path(path)))
    except (OSError, ValueError):
        return {}


def print_done(q, job, *, ports):
    """A done job's log, then how long it waited in the queue and ran (a job that ran), then its summary line; for a
    job whose test was answered from an existing record (it ran nothing), the summary says so. codeteam-land records
    the wait apart from the step's seconds (D433); the summary stays last, which records_pass needs.

    A job that ran and whose record holds a numeric build_seconds gets `, build B s` inside the parentheses (R-26,
    D585); a record that is missing, unreadable or without the number leaves the line as it was. The build part sits
    inside the parentheses because JOB_RAN (dan.timefmt.ran) and QUEUED (bin/codeteam-land) read
    `[^)\\n]+` after "job ", so both still parse the line. A non-null exit_reason follows the exit code inside the
    parentheses, `(exit -9, killed by SIGKILL)`, where the SUMMARY pattern (dan.testsel.records) reads it.

    The verdict is the job's result; with none, a job whose state is "broken" (a ccjin run with no verdict, settled by
    run_here) is BROKEN, and otherwise exit 0 is PASS and any other exit FAIL (a slot job's 65 included).
    The line ends `; record <path>` (`; answered from record <path>` for an answered job) only when the job has a
    record path: `zone-test: PASS (exit 0)` for a ccjin run."""
    if ports.files.exists(q / f"{job['ticket']}.log"):
        log = ports.files.read_text(q / f"{job['ticket']}.log", errors="replace")
        sys.stdout.write(log if log.endswith("\n") or not log else log + "\n")
    times = [job.get(key) for key in ("submitted", "started", "finished")]
    if not job.get("answered") and all(isinstance(t, (int, float)) for t in times):
        submitted, started, finished = times
        built = ports.rules.build_part(_read_record(job["record"], ports=ports))
        print(f"zone-tool: queued {int(floor_tenths(max(0, started - submitted)))} s, "
              f"ran {int(floor_tenths(max(0, finished - started)))} s (job {job['ticket']}{built})")
    code, path = job.get("exit"), job["record"]
    verdict = job.get("result") or ("BROKEN" if job.get("state") == "broken" else "PASS" if code == 0 else "FAIL")
    why = f", {job['exit_reason']}" if job.get("exit_reason") is not None else ""
    for result_id in job.get("result_ids") or ():
        print(f"result {result_id}")
    source = "answered from record" if job.get("answered") else "record"
    print(f"zone-test: {verdict} (exit {code}{why})" + (f"; {source} {path}" if path else ""))
