from buildq.runner.output import output


def descendants(pid: int) -> list[int]:
    """Every live process below pid, from one ps run. A pid taken before its tree is signaled names the descendants
    that would be reparented, and so lost to a tree walk, once their parent exits."""
    kids: dict[int, list[int]] = {}
    for line in output("ps", "-A", "-o", "pid=,ppid=").splitlines():
        child, parent = line.split()
        kids.setdefault(int(parent), []).append(int(child))
    below, stack = [], [pid]
    while stack:
        found = kids.get(stack.pop(), [])
        below += found
        stack += found
    return below
