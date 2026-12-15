from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.backups import Backups
from dan.runtime.output import Output
from dan.runtime.published import Published
from dan.runtime.records import Records

from pathlib import Path

from dan.manifest.landing import land_v55, landing, landing_branch
from dan.runtime.api_resume.branches import (
    kept_branches,
)
from dan.runtime.api_resume.settings import SWEEP_BRANCH_KINDS
from dan.runtime.git import content_matches, git_error_line

# Over 150 lines: its nested helpers (landed, wo_landed, content_in, clean_merge, where_of) share the refs the
# sweep reads once (local, keep, archives, merged, squashed, retired); split into files, each would take them all
# as arguments.


def sweep_landed_branches(session: Session, t, team, dry_run: bool) -> int:
    """Bob's rule (2026-10-23): no leftover branches when work is done, here or on GitHub.
    Deletes a codeteam-made branch (SWEEP_BRANCH_KINDS) that no worktree has checked out once
    its work has landed: its tip is in a kept branch (kept_branches), or, for worktree-<id>, a
    squash with the trailer `Worktree: <id>` is in a lane or exchange (last 60 days), or, for
    unit/<lane>/<f>, its lane or the team's target holds the branch's version of every file it
    changed (a squash). Its GitHub copy goes too when
    that copy has landed as well, and under [land] v55 so does its refs/backup/<branch> copy, by the same test,
    also when the branch is gone here. A branch whose work has not landed here stays, and so do its GitHub copies.
    A wo/<zone>/<wo> branch is judged by the landing tool's record of <wo> (wo_landed), not by walking every kept
    branch: a moot sweep over 228 such GitHub copies took over ten minutes that way.
    Under v55 a refs/backup/branches/<b> copy goes from GitHub alone (not as a SWEEP_BRANCH_KINDS branch) when <b>
    is not a branch here and its tip is in the base, and a refs/backup/req/<zone>/rwt-<request> copy goes from GitHub
    alone when its request is finished (v55_req_finished: named in a published row of its zone, with no live record
    and no folder). A req/ branch is never deleted here, nor its refs/heads copy on GitHub: a squash never holds its
    commits, so the landed test above cannot judge it."""
    ports = session.ports
    import fnmatch
    repo = str(t.repo)
    def git_lines(*a):
        r = ports.proc.capture(['git', '-C', repo, *a])
        return [l for l in r.stdout.splitlines() if l] if r.returncode == 0 else []
    local = {l.split()[1]: l.split()[0] for l in git_lines("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads")}
    keep = [b for b in sorted(kept_branches(session, t, team)) if b in local]
    # A copy of landing kept before a history rewrite is landed work too, as codeteam-land's landed_refs says: a
    # branch made before moot's 11-11 trailer rewrite holds the old hashes, which only the archive keeps (#3996).
    archives = git_lines("for-each-ref", "--format=%(refname)", "refs/archive/landing*")
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "") for l in git_lines("worktree", "list", "--porcelain")
                   if l.startswith("branch ")}
    github = t.backup and ports.proc.run(['git', '-C', repo, 'remote', 'get-url', 'origin'], stdin=None).returncode == 0
    remote = {}
    if github:
        listed = ports.proc.capture(['git', '-C', repo, 'ls-remote', '--heads', 'origin'])
        if listed.returncode:
            # A GitHub that cannot be read looked like one with nothing to delete: from 2026-11-13 14:23 the hourly
            # sweep left every team's landed branches there and said nothing (Orc-Moot #4248).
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
    landing_ref = landing_branch(t) if landing(t) and landing_branch(t) in local else t.base

    def ok(*a):
        return ports.proc.run(['git', '-C', repo, *a], stdin=None).returncode == 0

    retired = {}               # a retired wo/* branch -> its archive ref, pushed to GitHub before the branch goes there

    def clean_merge(c):
        """c merges two parents and its tree is exactly git's merge of them: no hand edit, no conflict resolved."""
        parents = (git_lines("rev-list", "--parents", "-n1", c) or [""])[0].split()[1:]
        if len(parents) != 2:
            return False
        r = ports.proc.capture(['git', '-C', repo, 'merge-tree', '--write-tree', *parents])
        tree = (r.stdout.splitlines() or [""])[0]
        return r.returncode == 0 and tree == (git_lines("rev-parse", f"{c}^{{tree}}") or [None])[0]

    def wo_landed(name, sha):
        """A work order branch has landed or been retired, by the landing tool's own record of it. Landed
        (<wo>.landed.json): the tip is the recorded tip, an older state of it, or on an archived landing (a copy made
        before a rewrite of the landing chain); or every commit outside the tip, landing and the archives is a clean
        merge (integration merged in after it landed); or, for a copy rebased since, every commit of its own has its
        patch in the recorded tip (`git cherry <tip>`, the work order's own range) or, failing that, on landing. A copy
        that predates a rewrite with no archive kept walks the whole old chain in `git cherry` (moot, 11-11: about 17 s
        each), once: it goes on its first sweep.
        Retired (<wo>.retired.json): wo-retire kept the tip under refs/archive/wo/<wo>, and this tip is that or an older
        state of it. No record: the generic test."""
        wo = name.rsplit("/", 1)[-1]
        if not ok("cat-file", "-e", f"{sha}^{{commit}}"):
            return False       # GitHub holds a commit this repo lacks: never delete it unseen
        rec = Records.load_json(session, wo_dir / f"{wo}.landed.json", None)
        if isinstance(rec, dict) and rec.get("tip"):
            if sha == rec["tip"] or any(ok("merge-base", "--is-ancestor", sha, k) for k in (rec["tip"], *archives)):
                return True
            # Integration merged in after it landed: every commit outside the recorded tip, landing and the archived
            # landings is a merge whose tree is git's own merge of its parents, so it holds nothing of its own. Landing
            # squashes a work order, so `git cherry landing` never matches its commits one by one (moot #3996).
            own = git_lines("rev-list", sha, "--not", rec["tip"], landing_ref, *archives)
            if own and len(own) <= 50 and all(clean_merge(c) for c in own):
                return True
            return any(r.returncode == 0 and not any(l.startswith("+") for l in r.stdout.splitlines())
                       for r in (ports.proc.capture(['git', '-C', repo, 'cherry', up, sha])
                                 for up in (rec["tip"], landing_ref)))
        if ports.files.exists(wo_dir / f'{wo}.retired.json'):
            archive = f"refs/archive/wo/{wo}"
            if not ok("merge-base", "--is-ancestor", sha, archive):
                return False
            retired[name] = archive
            return True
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

    def where_of(b, go_local, go_remote, go_backup):
        """Where branch b goes from, and the archive ref a retired work order keeps on GitHub when a copy goes there."""
        return " and ".join(w for w, on in (("here", go_local), ("GitHub", go_remote), ("GitHub backup", go_backup))
                            if on) + (f"; {retired[b]} kept on GitHub"
                                      if (go_remote or go_backup) and b in retired else "")

    backups = Backups.sweep_backups(session, t, repo) if github else {}
    legacy = lambda b: (b.startswith("branches/") and b in backups and b.removeprefix("branches/") not in local
                        and ok("cat-file", "-e", f"{backups[b]}^{{commit}}")
                        and ok("merge-base", "--is-ancestor", backups[b], t.base))
    req_finished = Published.v55_req_finished(session, t) if land_v55(t) else None
    n = 0
    for b in sorted(set(local) | set(remote) | set(backups)):
        if legacy(b) or swept_request_backup(b, backups, req_finished):
            go_local, go_remote, go_backup = False, False, True
        elif not ours(b):
            continue
        else:
            go_local = b in local and landed(b, local[b])
            go_remote = b in remote and landed(b, remote[b])
            go_backup = b in backups and landed(b, backups[b])
        if b in local and not go_local and not swept_request_backup(b, backups, req_finished):
            continue           # not landed here: the work stays, and so do its GitHub copies
        if not (go_local or go_remote or go_backup):
            continue
        if (go_remote or go_backup) and b in retired and not dry_run:
            # The backup mirrors branches only, so a retired work order's GitHub copies are its only copies off this
            # machine: its archive ref goes to GitHub first, and the copies stay there if that push fails.
            if not ok("push", "-q", "origin", f"{retired[b]}:{retired[b]}"):
                Output.say_line(session, f"kept {b} on GitHub: pushing {retired[b]} there failed")
                if not go_local:
                    continue
                go_remote = go_backup = False
        if dry_run:
            Output.say_line(session, f"would delete landed branch {b} ({where_of(b, go_local, go_remote, go_backup)})")
            n += 1
            continue
        if go_local:
            ports.proc.run(['git', '-C', repo, 'branch', '-D', b], stdin=None)
        go_remote, go_backup = delete_github_copies(session, repo, b, go_remote, go_backup)
        if not (go_local or go_remote or go_backup):
            continue
        Output.say_line(session, f"deleted landed branch {b} ({where_of(b, go_local, go_remote, go_backup)})"); n += 1
    return n


def swept_request_backup(b: str, backups: dict, req_finished) -> bool:
    """Whether branch b is a request's refs/backup/req/... copy that goes from GitHub alone: its request is finished.
    req_finished is None outside [land] v55, where no request copy goes."""
    return req_finished is not None and b.startswith("req/") and b in backups and req_finished(b)


def delete_github_copies(session: Session, repo: str, b: str, go_remote: bool, go_backup: bool) -> tuple[bool, bool]:
    """Delete branch b's GitHub copies for sweep_landed_branches and drop_request_branches: its refs/heads
    copy when go_remote, its refs/backup/<b> copy when go_backup (b = branches/<x> deletes
    refs/backup/branches/<x>; b = req/<zone>/rwt-<name> deletes refs/backup/req/<zone>/rwt-<name>). Returns
    (go_remote, go_backup) for the copies now gone; a failed delete says why and keeps that copy."""
    ports = session.ports
    if go_remote:
        gone = ports.proc.capture(['git', '-C', repo, 'push', '-q', 'origin', '--delete', b])
        if gone.returncode:
            Output.say_line(session, f"kept {b} on GitHub: deleting it there failed ({git_error_line(gone)})")
            go_remote = False
    if go_backup:
        gone = ports.proc.capture(['git', '-C', repo, 'push', '-q', 'origin', '--delete', f'refs/backup/{b}'])
        if gone.returncode:
            Output.say_line(session, f"kept {b} on GitHub: deleting refs/backup/{b} there failed ({git_error_line(gone)})")
            go_backup = False
    return go_remote, go_backup
