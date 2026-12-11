"""One job's status line for `zone-tool job status`."""
from zone_tool.job_detail import job_detail


def job_line(j):
    cost = "-" if j.get("cost") is None else f"{j['cost']:g}"
    guarantee = f" guarantee={j['guarantee']}" if j.get("guarantee") else ""    # why the runner started it (D555)
    return (f"{j['ticket']} {j['class']} {j['state']} {j.get('team') or '-'} {j.get('session') or '-'} "
            f"{j.get('worktree') or '-'} cost={cost} {job_detail(j)}{guarantee}")
