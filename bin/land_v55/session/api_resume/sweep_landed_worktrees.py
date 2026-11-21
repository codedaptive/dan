from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_landed_worktrees(t: Team, team, dry_run: bool, only_lane: str = ""):
    """The design: standing worktrees stay; every other worktree goes once its work is
    accepted on exchange; work not yet accepted stays. Accepted is judged by content (the
    worktree's own diff reverse-applies onto exchange, integration or base), because a
    squash leaves neither ancestry nor, always, a trailer. Removed only when clean
    (untracked included), unlocked and nobody inside; branches are kept. A gauntlet's two
    sides go together once either side is accepted. only_lane: just that lane's worktrees."""
    repo = str(t.repo)
    standing = {str(host.lane_wt(t, n, r).resolve()): n for n, r in team["lanes"].items()}
    lane_dirs = {str(t.lane_dir(n).resolve()): n for n in team["lanes"]}
    lane_paths = sorted(((r.get("path") or "").rstrip("/"), n) for n, r in team["lanes"].items() if r.get("path") not in (None, "", "."))
    tiers = [(x, x) for x in (t.exchange, t.integration, t.base) if x and
             host.subprocess.run(["git", "-C", repo, "rev-parse", "-q", "--verify", x], capture_output=True).returncode == 0]
    trees = [tr for tr in host._worktrees(t.repo) if not tr.get("bare")]
    def lane_of(rp, head):
        lane = next((n for d, n in lane_dirs.items() if rp.startswith(d + "/")), None)
        if lane:
            return lane
        files = host.subprocess.run(["git", "-C", repo, "diff", "--name-only", f"{head}~1", head],
                               capture_output=True, text=True).stdout.split()
        hits = host.collections.Counter(n for f in files for lp, n in lane_paths if lp and f.startswith(lp + "/"))
        return hits.most_common(1)[0][0] if hits else None
    def lane_head(n):
        return host.subprocess.run(["git", "-C", str(host.lane_wt(t, n, team["lanes"][n])), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
    land_trees = set()
    if host.landing(t):              # v5: a registered work order tree goes when it lands (codeteam-land), not here
        for f in (t.root / "land" / "wo").glob("*.json"):
            try:
                land_trees.add(str(host.Path(host.json.loads(f.read_text())["tree"]).resolve()))
            except (OSError, ValueError, KeyError):
                pass
    def removable(tr):
        path = host.Path(tr.get("worktree", "")); rp = str(path.resolve()) if path.is_dir() else ""
        if not rp or rp in standing or rp in land_trees or tr.get("locked"):
            return None
        branch = str(tr.get("branch", "")).removeprefix("refs/heads/")
        if branch.startswith(("snap/", "pin/", "lane/")):
            return None
        if host._unit_open(team, branch):
            return None
        if not (rp.startswith(tuple(d + "/" for d in lane_dirs)) or "/.claude/worktrees/" in rp):
            return None
        if host.subprocess.run(["git", "-C", rp, "status", "--porcelain"], capture_output=True, text=True).stdout.strip():
            return None
        if host._someone_inside(path):
            return None
        return path, rp, branch, tr.get("HEAD", "")
    removed = host.retire_approved(t, team, dry_run, only_lane)
    cands = [c for c in map(removable, trees) if c]
    gauntlet = host.collections.defaultdict(list)
    for path, rp, branch, head in cands:
        m = host.re.match(r"stream/(.+)/[ab]$", branch)
        if m:
            gauntlet[m[1]].append((path, rp, branch, head))
            continue
        if only_lane and lane_of(rp, head) != only_lane:
            continue
        where = host._landed(repo, head, tiers)
        # A worktree with no commit of its own looks landed; when it is new, it is a lead
        # that has not started. "Its own" is measured against its lane's standing worktree:
        # cut from a lane head whose squashed work is already on exchange, its diff from
        # exchange is the lane's, not its own (CW3, SynapseKit 2026-10-22 18:57).
        # Such a worktree goes only once idle BUILD_IDLE_HOURS.
        lane = lane_of(rp, head)
        lh = lane_head(lane) if lane else ""
        beyond_lane = not (lh and host.subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", head, lh]).returncode == 0)
        no_own = not beyond_lane or not host._has_own_change(repo, head, tiers)
        if where and no_own and host._last_activity(path) > host.time.time() - host.BUILD_IDLE_HOURS * 3600:
            continue
        if where:
            removed += host._remove_wt(t, rp, f"accepted on {where}", dry_run)
    for slug, sides in gauntlet.items():
        if only_lane and not any(lane_of(sd[1], sd[3]) == only_lane for sd in sides):
            continue
        if any(host._landed(repo, side[3], tiers) for side in sides):
            for s in sides:
                removed += host._remove_wt(t, s[1], f"gauntlet {slug} decided", dry_run, drop_branch=True, branch=s[2])
    removed += host.sweep_closed_requests(t, team, dry_run, only_lane, tiers)
    removed += host.drop_approved_request_branches(t, team, dry_run, only_lane)
    host.say_line(f"accepted-worktree sweep{' ' + only_lane if only_lane else ''}: {'would remove' if dry_run else 'removed'} {removed}")
