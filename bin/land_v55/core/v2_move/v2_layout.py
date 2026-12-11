# v2_layout: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- moving a v2 team over (spec §11)

def v2_layout(team):
    """What a v2 team has: the exchange branch, the lane branches, and every worktree sorted by its v2 role."""
    ex = team.exchange
    prefix = team.m.get("lane_branch_prefix", "lane/")
    wts, cur = [], {}
    for line in out(team.repo, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                wts.append(cur)
            cur = {}
        elif line.startswith("worktree "):
            cur["path"] = line[9:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].replace("refs/heads/", "", 1)
    root = str(team.root) + "/"
    kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
    for w in wts:
        if Path(w["path"]).resolve() == team.repo:
            kinds["other"].append(w)             # the base checkout: never retired
            continue
        rel = w["path"][len(root):] if w["path"].startswith(root) else None
        b = w.get("branch", "")
        if b == ex:
            kinds["exchange"].append(w)
        elif b == team.integration:
            kinds["integration"].append(w)
        elif b.startswith(prefix) and rel and rel.startswith("workcrews/"):
            kinds["lane"].append(w)
        elif rel and ("/requests/" in rel or (rel.startswith("workcrews/") and b.startswith("unit/"))):
            w["zone"] = rel.split("/")[1]       # a lead's request worktree, or a v1 unit worktree
            kinds["request"].append(w)
        elif rel and (rel.startswith("land/") or rel.startswith("wo/")):
            continue
        else:
            kinds["other"].append(w)
    lanes = [b[len(prefix):] for b in out(team.repo, "for-each-ref", "--format=%(refname:short)",
                                           f"refs/heads/{prefix}").splitlines() if b]
    return ex, prefix, kinds, lanes
