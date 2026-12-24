from pathlib import Path

from dan.ports.landing import LandingPorts


def move_branch(ports: LandingPorts, repo: Path, branch: str, before: str, after: str) -> None:
    ref = f"refs/heads/{branch}"
    git = ports.git_history
    git.update_ref(str(repo), ref, after, expected=before)
    if git.has_remote(str(repo), "origin"):
        git.push_ref(str(repo), "origin", ref, after)
