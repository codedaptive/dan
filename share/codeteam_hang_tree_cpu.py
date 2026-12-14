"""tree_cpu: CPU seconds of a process and its live descendants, for codeteam_hang.tree_cpu."""

from __future__ import annotations

host: object  # a live view of share/codeteam_hang.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_hang's behalf


def tree_cpu(root_pid: int, table: host.Mapping[int, tuple[int, float]] | None = None,
             exclude: tuple[int, ...] = (), *, sample=None) -> dict[int, float] | None:
    """Sample the root and live descendants, excluding each named pid's entire subtree."""
    if table is None:
        table = host._process_table()
    if table is None or root_pid not in table:
        return None
    children = host.defaultdict(list)
    for pid, (ppid, _) in table.items():
        children[ppid].append(pid)
    cpu_by_pid = {}
    pending = [root_pid]
    while pending:
        pid = pending.pop()
        if pid in exclude or pid in cpu_by_pid:
            continue
        cpu = (sample or host._rusage_cpu)(pid)
        if cpu is None:
            # An exiting child may not yet be accounted for by its parent: the whole sample is unknown.
            return None
        cpu_by_pid[pid] = cpu
        pending.extend(children[pid])
    return cpu_by_pid
