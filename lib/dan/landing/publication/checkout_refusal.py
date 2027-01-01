from pathlib import Path

from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.positions.checked_out import checked_out_in
from dan.landing.shared.commands import die
from dan.landing.validation.checkout import tracked_changes
from dan.model.errors import GitError, ProcessError
from dan.ports.files import is_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def _collisions(ports, wt, changes):
    status = ports.git_history.status(wt)
    return {
        item.path for item in changes if item.status == "A"
        and (status.get(item.path) == "??" or is_file(ports.files, Path(wt) / item.path))
    }


def _refuse(ports, team, wt, reason):
    refusal_fault(ports, team, wt, reason, 0)
    die(ports, reason)


def refuse_stale_checkout(ports: LandingPorts, team: LandingTeam) -> tuple[str, str] | None:
    """Refuse a publish that would strand work in a checkout on base; else return the base ref and the commit
    team.repo is clean at on it, or None when no worktree has base checked out."""
    base_name = team.m.get('base', 'main')
    base = f"refs/heads/{base_name}"
    target = f"refs/heads/{team.integration}"
    wt = str(team.repo)
    clean_at = None
    try:
        for wt in checked_out_in(ports, team.repo, base):
            if Path(ports.files.realpath(Path(wt))) != team.repo:
                _refuse(ports, team, wt, f"G8: {wt} has {base_name} checked out; move that worktree off "
                                         f"{base_name} (land never detaches it); nothing was moved")
            old = ports.git_history.resolve(wt, base)
            changed = tracked_changes(ports, wt, old, target)
            changed.update(_collisions(ports, wt, ports.git_history.changes(wt, old, target)))
            if changed:
                _refuse(ports, team, wt, f"G8: {wt} has changes at {', '.join(sorted(changed))}; nothing was moved")
            clean_at = base, old
    except (GitError, ProcessError, OSError) as error:
        _refuse(ports, team, wt, f"G8: cannot check {wt}: {error}; nothing was moved")
    return clean_at
