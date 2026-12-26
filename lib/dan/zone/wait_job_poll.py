"""Read a waited job once and say whether that read answers the wait."""
import sys

from dan.paths.env_name import env_name
from dan.paths.runner_beat_age import runner_beat_age
from dan.timefmt.env_seconds import env_seconds
from dan.zone.answer_gone_job import answer_gone_job
from dan.zone.job_process_gone import job_process_gone
from dan.zone.print_done import print_done
from dan.zone.read_job import read_job
from dan.zone.run_hung import run_hung
from dan.zone.runner_held import runner_held


def _settled(q, job, *, ports):
    """The exit for a job the queue shows done (0, its output printed) or broken (3, its BROKEN line), else None."""
    if job["state"] == "done":
        print_done(q, job, ports=ports)
        return 0
    if job["state"] == "broken":
        why = f", {job['exit_reason']}" if job.get("exit_reason") is not None else ""
        print(f"BROKEN: {job.get('reason')} (exit {job.get('exit')}{why})")
        return 3
    return None


def _gone_since(q, job, since, hung, *, ports):
    """When this wait first saw the running job gone (since, or now), or None while it is not. A job with a pid is gone
    when its process is (job_process_gone). A null pid is buildq's mark between running and spawning, so it is gone
    only while no runner serves the queue: none holds its lock, or the runner is hung and the job is not a fallback."""
    if job["state"] != "running":
        return None
    if job.get("pid") is None:
        gone = not runner_held(q, ports=ports) or (hung and not job.get("fallback"))
    else:
        gone = job_process_gone(job, ports=ports)
    return (since or ports.clock.now()) if gone else None


def _report_gone(job, since, hung, *, ports):
    """Whether a gone job is answered now: at once when the runner is hung and the job is not a fallback (its own
    client settles that), else after CCDAN_BUILDQ_GONE_GRACE seconds gone, the runner's ticks to settle it."""
    if hung and not job.get("fallback"):
        return True
    return ports.clock.now() - since >= env_seconds(env_name("CODETEAM_BUILDQ_GONE_GRACE"), 10, env=ports.env)


def wait_job_poll(q, ticket, gone=None, *, ports):
    """Read the job once, without starting a runner or sleeping. Returns (code, job, gone, held, why).

    code: the wait's exit when this read answers it, its output printed (0 done, 3 broken, 2 no such job, or
    answer_gone_job's exit for a job whose process is gone), else None. gone: when the wait first saw the running
    job gone, or None; the caller passes it to its next poll of the same ticket. held: whether a runner holds the
    queue. why: the reason no runner will take this queued job, its runner being hung, else None; nothing is
    printed for it."""
    job = read_job(q, ticket, ports=ports)
    if job is None:
        print(f"zone-tool: no such job {ticket}", file=sys.stderr)
        return 2, None, None, None, None
    if (code := _settled(q, job, ports=ports)) is not None:
        return code, job, None, None, None
    held = runner_held(q, ports=ports)
    stale = env_seconds(env_name("CODETEAM_BUILDQ_STALE"), 60, env=ports.env)
    reason = run_hung(q, held, runner_beat_age(q, ports=ports), stale, ports=ports)
    hung = reason is not None
    gone = _gone_since(q, job, gone, hung, ports=ports)
    if gone and _report_gone(job, gone, hung, ports=ports):
        return *answer_gone_job(q, job, ports=ports, hung=hung), gone, held, None
    why = f"the runner is not responding ({reason})" if hung and job["state"] == "queued" else None
    return None, job, gone, held, why
