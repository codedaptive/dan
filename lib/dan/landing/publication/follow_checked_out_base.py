from pathlib import Path

from dan.landing.positions.checked_out import checked_out_in
from dan.landing.publication.checkout_refusal import _collisions, _refuse, _tracked
from dan.landing.shared.literal_git import literal_git
from dan.model.errors import GitError, ProcessError
from dan.ports.files import is_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def _leftovers(ports, wt, old, changes, followed):
    root = Path(wt)
    return tuple(
        item.path for item in changes
        if item.status == "D" and item.path in followed and is_file(ports.files, root / item.path)
        and ports.files.read_bytes(root / item.path) == ports.git_history.blob(wt, f"{old}:{item.path}")
    )


def _follow(ports, wt, old, target):
    git = ports.git_history
    remaining = _tracked(ports, wt, target, target)
    if not old:
        return remaining
    changes = git.changes(wt, old, target)
    moved = _tracked(ports, wt, old, target)
    half = (moved & remaining) - set(git.changed_paths(wt, target, staged=True)) - set(git.changed_paths(wt, old))
    followed = moved - remaining
    blocked = ((moved & remaining) - half) | (_collisions(ports, wt, changes) - followed - half)
    if blocked:
        return blocked
    paths = tuple(item.path for item in changes if item.path not in followed)
    leftovers = _leftovers(ports, wt, old, changes, followed)
    try:
        if paths:
            literal_git(ports, wt, "restore", f"--source={target}", "--staged", "--worktree", "--", *paths)
        if leftovers:
            literal_git(ports, wt, "clean", "-fd", "--", *leftovers)
        return _tracked(ports, wt, target, target)
    except GitError as error:
        raise GitError(f"{', '.join(paths + leftovers)}: {error}") from error


def follow_checked_out_base(
    ports: LandingPorts, team: LandingTeam, old: str | None, target: str, change: str
) -> None:
    base = team.m.get("base", "main")
    wt = str(team.repo)
    try:
        for wt in checked_out_in(ports, team.repo, f"refs/heads/{base}"):
            if paths := _follow(ports, wt, old, target):
                problem = f"changes at {', '.join(sorted(paths))}"
                break
        else:
            return
    except (GitError, ProcessError) as error:
        problem = str(error)
    _refuse(ports, wt, f"G8: {base} is already at {target}; {wt}: {problem}; checkout changes are kept. "
                       f"Run land-verdict {change} pass to finish publishing once the checkout matches {target}")
