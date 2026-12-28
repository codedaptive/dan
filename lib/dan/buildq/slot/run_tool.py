POLL = 0.5


def run_tool(ports, signals, tool: str, args: list[str]) -> int:
    child = ports.proc.start_job([tool, *args], stream=False, env=ports.env, new_group=True, stdin_null=True)
    signals.started(child)
    while True:
        t = ports.clock.monotonic()
        signals.pass_on(t)
        code = ports.proc.wait(child, timeout=max(0.0, signals.next_due(t + POLL) - t))
        if code is not None:
            return code
