import re
from pathlib import Path

from dan.landing.shared.commands import git, out
from dan.ports.landing import LandingPorts


def v2_layout(ports: LandingPorts, team):
    """What a v2 team has: the exchange branch, the lane branches, and every worktree sorted by its v2 role."""
    ex = team.exchange
    prefix = team.m.get("lane_branch_prefix", "lane/")
    wts, cur = [], {}
    for line in out(ports, team.repo, "worktree", "list", "--porcelain").splitlines() + [""]:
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
        if Path(ports.files.realpath(Path(w["path"]))) == team.repo:
            kinds["other"].append(w)  # the base checkout: never retired
            continue
        rel = w["path"][len(root) :] if w["path"].startswith(root) else None
        b = w.get("branch", "")
        if b == ex:
            kinds["exchange"].append(w)
        elif b == team.integration:
            kinds["integration"].append(w)
        elif b.startswith(prefix) and rel and rel.startswith("workcrews/"):
            kinds["lane"].append(w)
        elif rel and ("/requests/" in rel or (rel.startswith("workcrews/") and b.startswith("unit/"))):
            w["zone"] = rel.split("/")[1]  # a lead's request worktree, or a v1 unit worktree
            kinds["request"].append(w)
        elif rel and (rel.startswith("land/") or rel.startswith("wo/")):
            continue
        else:
            kinds["other"].append(w)
    lanes = [
        b[len(prefix) :]
        for b in out(ports, team.repo, "for-each-ref", "--format=%(refname:short)", f"refs/heads/{prefix}").splitlines()
        if b
    ]
    return ex, prefix, kinds, lanes


def unpushed(ports: LandingPorts, team, ex, branch):
    """Files a v2 lane branch changes that are not on exchange: the lane's diff since its last merge with exchange
    (push-up squashed its earlier commits onto exchange and merged exchange back, so those are not counted)."""
    base = out(ports, team.repo, "merge-base", ex, branch)
    return [f for f in out(ports, team.repo, "diff", "--name-only", base, branch).splitlines() if f]


REVERT_SUBJECT = re.compile(r"^revert\((?P<zone>[^)]+)\): take (?P<sha>[0-9a-f]{7,40}) off exchange")


def exchange_reverts(ports: LandingPorts, team, ex):
    """[(revert sha, zone, reverted sha)] for the commits on exchange, not on integration before adopt (or anywhere
    on exchange's first-parent line after it), that took unfinished work off exchange before the move (moot R-343:
    subject `revert(<zone>): take <sha> off exchange ...`; [land] revert_pattern overrides)."""
    rx = re.compile(team.c("revert_pattern", REVERT_SUBJECT.pattern))
    out_ = []
    for line in out(ports, team.repo, "log", "--first-parent", "--format=%H %s", ex, "-n", "400").splitlines():
        sha, subj = line.split(" ", 1)
        m = rx.match(subj)
        if m:
            out_.append((sha, m["zone"], m["sha"]))
    return out_


def archive_stashes(ports: LandingPorts, team):
    """Every stash (the repository's one stash list, shared by its worktrees) kept as refs/archive/v2/stash/<n>
    before anything is retired: nothing in progress is lost (Bob, 2026-11-07). The stash list itself is left."""
    n = 0
    for i, sha in enumerate(out(ports, team.repo, "stash", "list", "--format=%H").splitlines()):
        git(ports, team.repo, "update-ref", f"refs/archive/v2/stash/{i}", sha)
        n += 1
    return n
