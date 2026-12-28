from pathlib import Path

from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.positions.checked_out import checked_out_in
from dan.landing.shared.commands import die
from dan.landing.validation.checkout import lfs_pointer_kept
from dan.model.errors import GitError, ProcessError
from dan.ports.files import is_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def _tracked(ports, wt, revision, target):
    git = ports.git_history
    staged = set(git.changed_paths(wt, revision, staged=True))
    unstaged = set(git.changed_paths(wt, revision)) - staged
    if not unstaged:
        return staged
    status = git.status(wt, untracked="no")
    return staged | {
        path for path in unstaged
        if status.get(path) != " M" or lfs_pointer_kept(ports, Path(wt), target, f" M {path}") is None
    }


def _collisions(ports, wt, changes):
    status = ports.git_history.status(wt)
    return {
        item.path for item in changes if item.status == "A"
        and (status.get(item.path) == "??" or is_file(ports.files, Path(wt) / item.path))
    }


def _refuse(ports, team, wt, reason):
    refusal_fault(ports, team, wt, reason, 0)
    die(ports, reason)


def refuse_stale_checkout(ports: LandingPorts, team: LandingTeam) -> None:
    base_name = team.m.get('base', 'main')
    base = f"refs/heads/{base_name}"
    target = f"refs/heads/{team.integration}"
    wt = str(team.repo)
    try:
        for wt in checked_out_in(ports, team.repo, base):
            if Path(ports.files.realpath(Path(wt))) != team.repo:
                _refuse(ports, team, wt, f"G8: {wt} has {base_name} checked out; move that worktree off "
                                         f"{base_name} (land never detaches it); nothing was moved")
            old = ports.git_history.resolve(wt, base)
            changed = _tracked(ports, wt, old, target)
            changed.update(_collisions(ports, wt, ports.git_history.changes(wt, old, target)))
            if changed:
                _refuse(ports, team, wt, f"G8: {wt} has changes at {', '.join(sorted(changed))}; nothing was moved")
    except (GitError, ProcessError, OSError) as error:
        _refuse(ports, team, wt, f"G8: cannot check {wt}: {error}; nothing was moved")
