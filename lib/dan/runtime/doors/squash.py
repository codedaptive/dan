from __future__ import annotations

from dan.runtime.output import Output

import re
import sys

from dan.ports.session import RuntimePorts, Session
from dan.runtime.doors.checks import OWN_TRAILERS
from dan.runtime.git import (
    commit_tree,
    git,
    head_branch,
    move_branch,
    out,
)


def carried_trailers(ports: RuntimePorts, repo, rng):
    """The git trailers of the commits in rng, in order, without duplicates (same key and value), less
    the ones codeteam writes on a squash. A squash keeps them, so a lane's reasons (push-checks'
    Interface-unchanged, Port-tests, Removal-minor) reach the commit Kong reviews (PC1, K-751)."""
    revs = rng if isinstance(rng, (list, tuple)) else [rng]
    raw = git(ports, repo, "log", "--reverse", "-z", "--format=%(trailers:unfold,only)", *revs, check=False).stdout
    seen, lines = set(), []
    for block in raw.split("\0"):
        for line in block.splitlines():
            key, sep, val = line.partition(":")
            key, val = key.strip(), val.strip()
            if not sep or not key or not val or " " in key or key.lower() in OWN_TRAILERS:
                continue
            if (key.lower(), val) not in seen:
                seen.add((key.lower(), val))
                lines.append(f"{key}: {val}")
    return lines


def originals(ports: RuntimePorts, repo, rng):
    revs = rng if isinstance(rng, (list, tuple)) else [rng]
    return out(ports, repo, "log", "--reverse", "--format=%s", *revs)


def push_range(ports: RuntimePorts, wt, tgt, lane):
    """The lane commits a push-up squashes: those since the lane's last push-up, not every lane commit
    exchange lacks. A push-up's squash leaves no ancestry back to the lane, so `tgt..HEAD` reached the
    lane's whole history (Kong pk-ledger-absent-s195: 37 old Request/Worktree trailers
    and a Squashes list going back to the lane's start). The last push point is the lane's merge of its
    own latest squash on tgt (push-up merges tgt into the lane right after)."""
    last = ""
    for rec in out(ports, wt, "log", tgt, "-50", "--format=%H%x00%B%x01", "--fixed-strings", "--grep", f"Lane: {lane}").split("\x01"):
        sha, _, body = rec.strip().partition("\x00")
        if sha and re.search(rf"^Lane:[ \t]*{re.escape(lane)}[ \t]*$", body, re.M):
            last = sha
            break
    if last:
        path = out(ports, wt, "rev-list", "--first-parent", "--ancestry-path", "--reverse", f"{last}..HEAD").split()
        if path:
            return [f"^{path[0]}", "HEAD", f"^{tgt}"]
    return [f"{tgt}..HEAD"]


def squash_message(subject, body_lines, trailers):
    """A squash's message: the subject, the `Squashes:` list in the body, and a last paragraph of
    trailers only, so git (and push-checks, through %(trailers)) reads every one (PC1: with the list
    in that paragraph, git read no trailers at all)."""
    return f"{subject}\n\nSquashes:\n{body_lines}\n\n" + "\n".join(trailers) + "\n"


def squash_onto(ports: RuntimePorts, t, src_wt, branch, msg):
    """One commit on top of `branch` with the tree of src_wt's HEAD, which must
    already contain `branch`. Moves `branch` (inside its own checkout when it has
    one) and returns the new commit."""
    if git(ports, src_wt, "merge-base", "--is-ancestor", branch, "HEAD", check=False).returncode:
        return None
    old = out(ports, t.repo, "rev-parse", branch)
    tree = out(ports, src_wt, "rev-parse", "HEAD^{tree}")
    if tree == out(ports, t.repo, "rev-parse", f"{old}^{{tree}}"):
        sys.exit(f"nothing to move: the files already match {branch}")
    if t.gate:
        # commit-tree runs no hook, so the team's gates judge what lands here (HK2).
        # After the pull-down check above, so the source's current gate scripts run.
        cmd = t.gate.format(target=branch)
        r = ports.proc.capture(["/bin/sh", "-c", cmd], cwd=src_wt)
        if r.returncode:
            tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
            sys.exit(f"gates refused the move to {branch} (`{cmd}` exit {r.returncode}):\n{tail}")
    new = commit_tree(ports, t.repo, tree, [old], msg)
    move_branch(ports, t.repo, branch, new, old)
    return new


def merge_into(session: Session, t, tier_or_wt, src):
    """Merge `src` into a checkout; on conflict abort and report."""
    ports = session.ports
    wt = tier_or_wt
    r = git(ports, wt, "merge", "--no-edit", "-q", src, check=False)
    if r.returncode:
        files = out(ports, wt, "diff", "--name-only", "--diff-filter=U")
        git(ports, wt, "merge", "--abort", check=False)
        Output.warn(session, f"merging {src} into {head_branch(ports, wt)} has conflicts in: {files or r.stderr.strip()}; "
             f"{head_branch(ports, wt)} left as it was")
        return False
    return True


def unit_provenance(ports: RuntimePorts, lw, branch):
    """The Agent/Model/Effort trailers that share/claude-hooks/provenance.py put on the branch's unit
    commits, each distinct set once, so the squash keeps who wrote the request (Bob, 2026-10-31)."""
    log = out(ports, lw, "log", f"HEAD..refs/heads/{branch}", "--no-merges",
              "--format=%x00%(trailers:key=Agent,key=Model,key=Effort,unfold)")
    seen, lines = set(), []
    for rec in log.split("\0"):
        cur = {}
        for l in rec.splitlines() + ["Agent: "]:
            k, _, v = l.partition(": ")
            if k == "Agent" and cur.get("Agent"):
                key = (cur["Agent"], cur.get("Model", "unknown"), cur.get("Effort", "unknown"))
                if key not in seen:
                    seen.add(key); lines += [f"Agent: {key[0]}", f"Model: {key[1]}", f"Effort: {key[2]}"]
                cur = {}
            if k in ("Agent", "Model", "Effort") and v.strip():
                cur[k] = v.strip()
    return "".join(l + "\n" for l in lines)
