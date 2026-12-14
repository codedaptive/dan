"""zone-tool job status [<ticket>]: the runner's budget and swap, then a line per job."""
from dan.zone.job_line import job_line
from dan.zone.read_jobs import read_jobs
from dan.zone.read_runner_state import read_runner_state
from dan.zone.runner_held import runner_held


def cmd_job_status(args, *, ports):
    """zone-tool job status [<ticket>]: the runner's budget and swap, then a line for each queued and
    running job (with a ticket: that job in any state)."""
    q = ports.queue
    st = read_runner_state(q, ports=ports)
    if st is None or not runner_held(q, ports=ports):
        print("runner: not running")
    else:
        print(f"budget {st['used']:g}/{st['budget']:g} swap {st['swap']:.2f}/{st['swap_max']:g}"
              + (" HOLD dev" if st["swap_hold"] else ""))
    jobs = read_jobs(q, ports=ports)
    for j in [j for j in jobs if j["ticket"] in args] if args else [j for j in jobs if j["state"] in ("queued", "running")]:
        print(job_line(j, ports=ports))
    return 0
