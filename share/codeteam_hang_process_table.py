"""_process_table: every live process's parent and CPU seconds from ps, for codeteam_hang._process_table."""

from __future__ import annotations

host: object  # a live view of share/codeteam_hang.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_hang's behalf


def _process_table() -> dict[int, tuple[int, float]] | None:
    try:
        listing = host.subprocess.run(["ps", "-A", "-o", "pid=,ppid=,time="],
                                      capture_output=True, text=True, check=True).stdout
        return parse_process_table(listing)
    except (OSError, host.subprocess.CalledProcessError):
        return None


def parse_process_table(listing):
    try:
        table = {}
        for line in listing.splitlines():
            pid, ppid, cpu = line.split()
            table[int(pid)] = (int(ppid), host.parse_cputime(cpu))
        return table
    except ValueError:
        return None
