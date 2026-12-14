"""Runtime.backup_branches: the team's branches to mirror."""


def backup_branches(self):
    """Branches to mirror: lane branches, exchange, integration, the landing branch for
    non-lab teams that land, and branches checked out in the team's worktrees (work in progress).
    Under branch flow v5.4, a landed work order's tree is deleted, so until promotion its commits
    exist only on landing. Under [land] v55 every zone/* branch is listed too, since the worktree
    scan may not see them (a detached folder has no branch). Never the base (shipped by the session that owns
    shipping), other teams' pins, codeteam-land's land/ tree branches or request leads' worktree-* branches."""
    from codeteam2.program import v1
    t = self.team.t
    repo = str(t.repo)
    heads = v1.git(repo, "for-each-ref", "--format=%(refname:short)", f"refs/heads/{t.prefix}",
                   check=False).stdout.split()
    if v1.land_v55(t):
        heads += v1.git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/zone/",
                        check=False).stdout.split()
    heads += [b for b in (t.exchange, t.integration) if b]
    if not t.lab and v1.landing(t):
        heads.append(v1.landing_branch(t))
    wt = v1.git(repo, "worktree", "list", "--porcelain", check=False).stdout
    heads += [l.split("refs/heads/", 1)[1] for l in wt.splitlines() if l.startswith("branch refs/heads/")]
    return self._mirrorable(repo, heads, t.base)


def _mirrorable(repo: str, heads: list[str], base: str) -> list[str]:
    """Filter candidate heads to existing mirrorable branches in input order, without duplicates."""
    from codeteam2.program import v1
    out = []
    for b in heads:
        if b.startswith("pin/"):
            continue        # another team's read-only pin of this repo: theirs, not this team's work
        if b.startswith("land/"):
            continue        # codeteam-land's landing tree: reset to integration for every landing
        if b.startswith("worktree-"):
            continue        # a request lead's branch: its work reaches the remote through the lane once accepted,
                            # and Time Machine holds it meanwhile (WB1, Bob 2026-10-28: these piled up on the remote)
        if b and b != base and b not in out and v1.git(repo, "rev-parse", "--verify", "-q",
                                                          f"refs/heads/{b}", check=False).returncode == 0:
            out.append(b)
    return out
