"""Runtime.backup_branches: the team's branches to mirror."""
from dan.manifest.landing import land_v55, landing, landing_branch
from dan.model.errors import GitError
from dan.paths.is_zone_head import ZONE_HEAD_PREFIXES


def backup_branches(self):
    """Branches to mirror.

    Without [land] v55: lane branches, exchange and integration. Under [land] v55: integration and every
    zone/*, zone-replay/* and checkpoint/* branch, since the worktree scan may not see them (a detached folder
    has no branch). Exchange is not listed. No lane branch is mirrored, whether listed or checked out in a
    worktree, unless the lane prefix is itself a zone head prefix.

    Both add the landing branch for non-lab teams that land, and the other branches checked out in the team's
    worktrees. Under branch flow v5.4 a landed work order's tree is deleted, so until promotion its commits
    exist only on landing. Never the base, other teams' pins, codeteam-land's land/ tree branches or request
    leads' worktree-* branches."""
    t = self.team.mirror
    git = self.ports.session_git
    repo = str(t.repo)
    if land_v55(t):
        heads = [h for prefix in ZONE_HEAD_PREFIXES for h in _heads(git, repo, prefix)]
        heads += [t.integration] if t.integration else []
    else:
        heads = _heads(git, repo, t.prefix)
        heads += [b for b in (t.exchange, t.integration) if b]
    if not t.lab and landing(t):
        heads.append(landing_branch(t))
    try:
        trees = git.worktrees(repo)
    except GitError:
        trees = []
    checked_out = [w.branch[11:] for w in trees if w.branch and w.branch.startswith("refs/heads/")]
    if land_v55(t) and t.prefix not in ZONE_HEAD_PREFIXES:
        checked_out = [b for b in checked_out if not b.startswith(t.prefix)]
    heads += checked_out
    return _mirrorable(git, repo, heads, t.base)


def _heads(git, repo, prefix):
    try:
        return git.short_heads(repo, prefix)
    except GitError:
        return []


def _mirrorable(git, repo: str, heads: list[str], base: str) -> list[str]:
    """Filter candidate heads to existing mirrorable branches in input order, without duplicates."""
    out = []
    for b in heads:
        if b.startswith("pin/"):
            continue        # another team's read-only pin of this repo: theirs, not this team's work
        if b.startswith("land/"):
            continue        # codeteam-land's landing tree: reset to integration for every landing
        if b.startswith("worktree-"):
            continue        # a request lead's branch: its work reaches the remote through the lane once accepted,
                            # and Time Machine holds it meanwhile (WB1, Bob 2026-10-28: these piled up on the remote)
        if b and b != base and b not in out:
            try:
                git.resolve(repo, f"refs/heads/{b}")
            except GitError:
                continue
            out.append(b)
    return out
