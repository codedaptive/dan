"""Whether a process runs under another, read from one process table through the proc port."""
from dan.buildq.process_table import process_table


def runs_under(proc, pid, ancestor):
    """True when ancestor is pid or one of pid's parents; an unreadable table answers False."""
    if type(ancestor) is not int or ancestor <= 0:
        return False
    table = process_table(proc)
    seen = set()
    while pid > 0 and pid not in seen:
        if pid == ancestor:
            return True
        seen.add(pid)
        pid = table.get(pid, (0, 0.0))[0]
    return False
