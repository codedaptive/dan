from dan.model.errors import ProcessError


def swap_fraction(proc) -> float:
    """How much of memory is in real use, 0 to 1: 1 less macOS's free percentage (kern.memorystatus_level), which counts
    file cache and other memory the system takes back at once as free. Swap used is no signal (Bob, 2026-11-08: the
    guard held dev at 90% swap used while 90% of RAM was free, mostly cached files; swap stays allocated after the
    pressure is gone). The name stays for the queue file and the deck."""
    try:
        level = float(proc.run(["/usr/sbin/sysctl", "-n", "kern.memorystatus_level"]).text().strip())
    except (ProcessError, OSError, ValueError):
        return 0.0
    return max(0.0, min(1.0, 1 - level / 100))
