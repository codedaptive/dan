from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.output import Output
from dan.runtime.records import Records

from pathlib import Path

from dan.manifest.landing import landing
from dan.runtime.api_resume.branches import (
    kept_branches,
)
from dan.runtime.api_resume.settings import SWEEP_BRANCH_KINDS
from dan.runtime.git import content_matches, git_error_line


def sweep_landed_branches(session: Session, t, team, dry_run: bool) -> int:
    """Bob's rule (2026-10-23): no leftover branches when work is done, here or on GitHub.
    Deletes a codeteam-made branch (SWEEP_BRANCH_KINDS) that no worktree has checked out once
    its work has landed: its tip is in a kept branch (kept_branches), or, for worktree-<id>, a
    squash with the trailer `Worktree: <id>` is in a lane or exchange (last 60 days), or, for
    unit/<lane>/<f>, its lane or the team's target holds the branch's version of every file it
    changed (a squash). Its GitHub copy goes too when that copy has landed as well, by the same test, also when the
    branch is gone here. A branch whose work has not landed here stays, and so do its GitHub copies.
    A wo/<zone>/<wo> branch is judged by the landing tool's record of <wo> (wo_landed), not by walking every kept
    branch: a moot sweep over 228 such GitHub copies took over ten minutes that way.
    A req/ branch is never deleted here, nor its refs/heads copy on GitHub: a squash never holds its
    commits, so the landed test above cannot judge it."""
    ports = session.ports
    import fnmatch
    repo = str(t.repo)
    def git_lines(*a):
        r = ports.proc.capture(['git', '-C', repo, *a])
        return [l for l in r.stdout.splitlines() if l] if r.returncode == 0 else []
    local = {l.split()[1]: l.split()[0] for l in git_lines("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads")}
    keep = [b for b in sorted(kept_branches(session, t, team)) if b in local]
    archives = git_lines("for-each-ref", "--format=%(refname)", "refs/archive/landing*")
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "") for l in git_lines("worktree", "list", "--porcelain")
                   if l.startswith("branch ")}
    github = t.origin_cleanup and ports.proc.run(['git', '-C', repo, 'remote', 'get-url', 'origin'], stdin=None).returncode == 0
    remote = {}
    if github:
        listed = ports.proc.capture(['git', '-C', repo, 'ls-remote', '--heads', 'origin'])
        if listed.returncode:
            Output.warn(session, f"GitHub branches not read ({git_error_line(listed)}); none deleted there")
        for l in listed.stdout.splitlines() if listed.returncode == 0 else []:
            sha, ref = l.split()
            remote[ref.replace("refs/heads/", "")] = sha
    ours = lambda b: any(fnmatch.fnmatch(b, g) for g in SWEEP_BRANCH_KINDS) and b not in checked_out and b not in keep
    merged = set()
    for k in keep:
        merged.update(git_lines("for-each-ref", f"--merged={k}", "--format=%(refname:short)", "refs/heads"))
    squashed = set()
    lane_refs = [k for k in keep if k.startswith(t.prefix) or k == t.target]
    if lane_refs:
        squashed = set(" ".join(git_lines("log", *lane_refs, "--since=60.days",
                                          "--format=%(trailers:key=Worktree,valueonly)")).split())

    def content_in(sha, k):
        """Every file the branch changed since it left k holds the branch's version in k:
        the branch was squashed into k (how units land in their lane)."""
        base = ports.proc.capture(['git', '-C', repo, 'merge-base', k, sha]).stdout.strip()

        def names(a, b):
            diff = ports.proc.capture(["git", "-C", repo, "diff", "--name-only", "--no-renames", a, b])
            return set(diff.stdout.split("\n")) - {""}

        return content_matches(base, sha, k, names)

    wo_dir = Path(t.root) / "land" / "wo" if landing(t) and getattr(t, "root", None) else None

    def ok(*a):
        return ports.proc.run(['git', '-C', repo, *a], stdin=None).returncode == 0

    def clean_merge(c):
        """c merges two parents and its tree is exactly git's merge of them: no hand edit, no conflict resolved."""
        parents = (git_lines("rev-list", "--parents", "-n1", c) or [""])[0].split()[1:]
        if len(parents) != 2:
            return False
        r = ports.proc.capture(['git', '-C', repo, 'merge-tree', '--write-tree', *parents])
        tree = (r.stdout.splitlines() or [""])[0]
        return r.returncode == 0 and tree == (git_lines("rev-parse", f"{c}^{{tree}}") or [None])[0]

    def wo_landed(name, sha):
        """Whether a work order branch has landed, by the landing tool's own record of it. Landed
        (<wo>.landed.json): the tip is the recorded tip, an older state of it, or on an archived landing (a copy made
        before a rewrite of the landed history); or every commit outside the tip, the base and the archives is a clean
        merge (integration merged in after it landed); or, for a copy rebased since, every commit of its own has its
        patch in the recorded tip (`git cherry <tip>`, the work order's own range) or, failing that, on the base. A copy
        that predates a rewrite with no archive kept walks the whole old chain in `git cherry` (moot, 11-11: about 17 s
        each), once: it goes on its first sweep.
        Retired (<wo>.retired.json): given up, not landed, so its branch is kept. No record: None, the generic test."""
        wo = name.rsplit("/", 1)[-1]
        if not ok("cat-file", "-e", f"{sha}^{{commit}}"):
            return False
        rec = Records.load_json(session, wo_dir / f"{wo}.landed.json", None)
        if isinstance(rec, dict) and rec.get("tip"):
            if sha == rec["tip"] or any(ok("merge-base", "--is-ancestor", sha, k) for k in (rec["tip"], *archives)):
                return True
            own = git_lines("rev-list", sha, "--not", rec["tip"], t.base, *archives)
            if own and len(own) <= 50 and all(clean_merge(c) for c in own):
                return True
            return any(r.returncode == 0 and not any(l.startswith("+") for l in r.stdout.splitlines())
                       for r in (ports.proc.capture(['git', '-C', repo, 'cherry', up, sha])
                                 for up in (rec["tip"], t.base)))
        if ports.files.exists(wo_dir / f'{wo}.retired.json'):
            return False
        return None

    def landed(name, sha):
        if wo_dir and name.startswith("wo/"):
            verdict = wo_landed(name, sha)
            if verdict is not None:
                return verdict
        if name.startswith("worktree-") and name.removeprefix("worktree-") in squashed:
            return True
        if local.get(name) == sha and name in merged:
            return True
        if ports.proc.run(['git', '-C', repo, 'cat-file', '-e', f'{sha}^{{commit}}'], stdin=None).returncode:
            return False       # GitHub holds a commit this repo lacks: never delete it unseen
        if any(ports.proc.run(['git', '-C', repo, 'merge-base', '--is-ancestor', sha, k], capture="inherit", stdin=None).returncode == 0
               for k in (*keep, *archives)):
            return True
        if name.startswith("unit/"):
            parts = name.split("/")
            homes = [k for k in (t.prefix + parts[1] if len(parts) > 2 else "", t.target) if k in keep]
            return any(content_in(sha, k) for k in homes)
        return False

    def where_of(go_local, go_remote):
        """Where a branch goes from."""
        return " and ".join(w for w, on in (("here", go_local), ("GitHub", go_remote)) if on)

    n = 0
    for b in sorted(set(local) | set(remote)):
        if not ours(b):
            continue
        go_local = b in local and landed(b, local[b])
        go_remote = b in remote and landed(b, remote[b])
        if b in local and not go_local:
            continue
        if not (go_local or go_remote):
            continue
        if dry_run:
            Output.say_line(session, f"would delete landed branch {b} ({where_of(go_local, go_remote)})")
            n += 1
            continue
        if go_local:
            ports.proc.run(['git', '-C', repo, 'branch', '-D', b], stdin=None)
        go_remote = go_remote and delete_github_copies(session, repo, b)
        if not (go_local or go_remote):
            continue
        Output.say_line(session, f"deleted landed branch {b} ({where_of(go_local, go_remote)})")
        n += 1
    return n


def delete_github_copies(session: Session, repo: str, b: str) -> bool:
    """Delete branch b's refs/heads copy on origin, for sweep_landed_branches. Returns whether it is gone; a failed
    delete says why and keeps the copy."""
    gone = session.ports.proc.capture(['git', '-C', repo, 'push', '-q', 'origin', '--delete', b])
    if gone.returncode:
        Output.say_line(session, f"kept {b} on GitHub: deleting it there failed ({git_error_line(gone)})")
        return False
    return True
