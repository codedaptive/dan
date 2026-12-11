host: object  # set by bin/codeteam-own before this file runs: its globals, read at call time


def exit_status(pid: int) -> int:
    """Wait for the spawned command and return its exit status, or 128 plus the signal number if it was signalled; a
    wait a forwarded signal interrupts is waited again."""
    while True:
        try:
            _, status = host.os.waitpid(pid, 0)
            break
        except InterruptedError:
            continue
    code = host.os.waitstatus_to_exitcode(status)
    return code if code >= 0 else 128 - code
