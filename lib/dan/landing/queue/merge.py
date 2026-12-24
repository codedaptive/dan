from pathlib import Path

from dan.landing.shared.commands import out
from dan.ports.landing import LandingPorts


def merge_failure(tree: str | Path, result, *, ports: LandingPorts) -> str:
    """Why a merge in a work order tree failed: its conflicted files, or, when there are none (git refused to start,
    say over a local change), git's own words. tessera #3945: an empty 'conflicts in:' list named nothing."""
    files = out(ports, tree, "diff", "--name-only", "--diff-filter=U")
    if files:
        return f"conflicts in:\n{files}"
    said = "\n".join(f"  {line}" for line in f"{result.stderr or ''}\n{result.stdout or ''}".strip().splitlines()[-12:])
    return f"failed with no conflicted file; git said:\n{said or '  nothing'}"
