host: object  # set by bin/codeteam-own before this file runs: its globals, read at call time


def refused(argv: list[str]) -> str | None:
    """Name what is refused (the program, or what is wrong with the command), or None for ssh with an optional
    fixed-form /usr/bin/timeout."""
    if not argv:
        return "no command"
    program = argv[0]
    if program == "/usr/bin/timeout":
        if len(argv) < 3:
            return "/usr/bin/timeout (no command)"
        if host.re.fullmatch(r"\d+(\.\d+)?[smhd]?", argv[1]) is None:
            return "/usr/bin/timeout (invalid duration)"
        program = argv[2]
    if program in ("ssh", host.SSH):
        return None
    return program or "empty program"
