"""zone-tool job status [<ticket>]: the runner's budget and swap, then a line per job."""
from zone_tool.job_line import job_line
from zone_tool.queue_dir import queue_dir
from zone_tool.read_jobs import read_jobs
from zone_tool.read_runner_state import read_runner_state
from zone_tool.runner_held import runner_held


def cmd_job_status(args):
    """zone-tool job status [<ticket>]: the runner's budget and swap, then a line for each queued and
    running job (with a ticket: that job in any state)."""
    q = queue_dir()
    st = read_runner_state(q)
    if st is None or not runner_held(q):
        print("runner: not running")
    else:
        print(f"budget {st['used']:g}/{st['budget']:g} swap {st['swap']:.2f}/{st['swap_max']:g}"
              + (" HOLD dev" if st["swap_hold"] else ""))
    jobs = read_jobs(q)
    for j in [j for j in jobs if j["ticket"] in args] if args else [j for j in jobs if j["state"] in ("queued", "running")]:
        print(job_line(j))
    return 0
