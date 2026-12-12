import os

from zone_tool.jin_team import jin_team


def cmd_jin_team(args: list[str]) -> int:
    """Print jin-team and exit 0 for a ccjin team; otherwise exit 1 silently."""
    if not jin_team(os.environ):
        return 1
    print("jin-team")
    return 0
