import sys

from dan.zone.jin_team import jin_team


def cmd_jin_team(args: list[str], *, ports) -> int:
    """Print jin-team and exit 0 for a ccjin team; exit 1 silently when it is not one; exit 2 with the error on
    stderr when the answer cannot be had."""
    try:
        found = jin_team(ports.env, ports=ports)
    except Exception as error:
        print(f"zone-tool jin-team: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    if not found:
        return 1
    print("jin-team")
    return 0
