import os

from buildq.runner.output import output


def kill_tree(pid: int, sig: int) -> None:
    """Signals a job's process and everything below it, children first, never the runner. A build the runner
    is stopping may be the very process that once started it, so the walk skips the runner and its ancestors and
    does not descend through the runner. The job's own pid is signaled even when it is such an ancestor: it is the
    process being stopped, and a signal to a parent does not reach its children."""
    me = os.getpid()
    if pid == me:
        return
    parent_of = {}
    for line in output("ps", "-A", "-o", "pid=,ppid=").splitlines():
        child, parent = line.split()
        parent_of[int(child)] = int(parent)
    ancestors, p = set(), me
    while parent_of.get(p, 0) > 0 and parent_of[p] not in ancestors:
        p = parent_of[p]
        ancestors.add(p)
    kids: dict[int, list[int]] = {}
    for child, parent in parent_of.items():
        kids.setdefault(parent, []).append(child)
    below, stack = [], [pid]
    while stack:
        for child in kids.get(stack.pop(), []):
            if child != me:
                stack.append(child)
                if child not in ancestors:
                    below.append(child)
    for target in [*reversed(below), pid]:
        try:
            os.kill(target, sig)
        except (ProcessLookupError, PermissionError):
            pass
