"""Supervise the slot tool and forward delayed terminal signals."""
POLL = 0.5  # seconds between checks for a due INT or QUIT while the tool runs


def run_tool(ports, signals, tool: str, args: list[str]) -> int:
    """The tool's raw return code (minus the signal number when a signal killed it); stdin, stdout and stderr are
    inherited."""
    child = ports.proc.start_job([tool, *args], stream=False)
    signals.started(child)
    while True:
        t = ports.clock.monotonic()
        signals.pass_on(t)
        code = ports.proc.wait(child, timeout=max(0.0, signals.next_due(t + POLL) - t))
        if code is not None:
            return code
