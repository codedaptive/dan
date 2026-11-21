host: object  # set by bin/codeteam-own before this file runs: its globals, read at call time


def command(argv: list[str]) -> list[str]:
    """Pin bare ssh in an admitted command without changing the caller's argv."""
    cmd = list(argv)
    program = 2 if cmd[0] == "/usr/bin/timeout" else 0
    if cmd[program] == "ssh":
        cmd[program] = host.SSH
    return cmd
