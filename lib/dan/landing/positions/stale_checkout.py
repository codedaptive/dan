from dan.landing.shared.commands import die
from dan.model.errors import GitError
from dan.ports.git import HistoryGit
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def _moved_paths(history: HistoryGit, repo: str, old: str, target: str) -> set[str]:
    try:
        ancestor = old and history.is_ancestor(repo, old, target)
    except GitError:
        ancestor = False
    if not ancestor:
        parents = history.log(repo, (target,), limit=1)[0].parents
        if not parents:
            return set(history.tree(repo, target))
        old = parents[0]
    return set(history.changed_paths(repo, old, target))


def refuse_stale_checkout_after_move(ports: LandingPorts, team: LandingTeam, old: str, target: str) -> None:
    repo = str(team.repo)
    history = ports.git_history
    try:
        if history.resolve(repo) != target:
            return
    except GitError:
        return
    dirty = history.status(repo, untracked="no")
    if not dirty:
        return
    stale = dirty.keys() & _moved_paths(history, repo, old, target)
    if stale:
        die(ports, f"accept-positions refused: {team.m.get('base', 'main')} moved to {target}, but checkout "
                   f"{repo} still holds content from before the move in its index or worktree for: "
                   f"{', '.join(sorted(stale))}. Nothing was accepted.")
