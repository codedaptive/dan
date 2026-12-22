from pathlib import Path

from dan.ports.landing import LandingPorts


def own_commit_sides(ports: LandingPorts, top: Path, base: str) -> list[str]:
    """Merge parents whose histories are excluded from the request's own commits."""
    from dan.landing.checks.record import git_stdout

    merges = git_stdout(ports, top, "rev-list", "--merges", "--parents", f"{base}..HEAD")
    return [side for line in merges.splitlines() for side in line.split()[2:]]
