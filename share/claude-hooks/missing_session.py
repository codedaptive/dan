import sys


def missing_session() -> None:
    print("codex-thread: CODETEAM_SESSION is missing", file=sys.stderr)
