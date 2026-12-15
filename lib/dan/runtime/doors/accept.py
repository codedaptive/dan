from __future__ import annotations

from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.runtime.registry import Registry

import sys
from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.accepted import sweep_landed_worktrees
from dan.runtime.api_resume.requests import drop_request_branches
from dan.runtime.doors.checks import (
    check_feature,
    lane_worktree,
)
from dan.runtime.doors.squash import unit_provenance
from dan.runtime.git import (
    checked_out_path,
    content_matches,
    git,
    out,
)
from dan.runtime.storage import scratch_file


def _worktree_of(ports: RuntimePorts, t, branch):
    """The path of the worktree that has `branch` checked out, else None."""
    return checked_out_path(git(ports, t.repo, "worktree", "list", "--porcelain").stdout, branch)


def _in_lane(ports: RuntimePorts, t, lb, branch, wid):
    """The branch's work is on lane branch lb: its tip is in lb, a squash with the trailer
    `Worktree: <wid>` is in lb, or lb holds the branch's version of every file it changed."""
    tip = out(ports, t.repo, "rev-parse", f"refs/heads/{branch}")
    if git(ports, t.repo, "merge-base", "--is-ancestor", tip, lb, check=False).returncode == 0:
        return True
    trailers = out(ports, t.repo, "log", lb, "--since=60.days", "--format=%(trailers:key=Worktree,valueonly)").split()
    if wid in trailers:
        return True
    base = git(ports, t.repo, "merge-base", lb, tip, check=False).stdout.strip()

    def names(a, b):
        return set(out(ports, t.repo, "diff", "--name-only", "--no-renames", a, b).splitlines())

    return content_matches(base, tip, lb, names)


def cmd_accept(session: Session, t, args):
    """A lane's accept step (2026-10-24): squash a finished request worktree's branch into the
    lane's standing worktree and commit it with the trailers `Request: <feature>` and
    `Worktree: <id>`. Lanes ran this as plain git, and auto mode's classifier refused it;
    as a codeteam command it is pre-approved."""
    ports = session.ports
    team = Records.load_team(session, t)
    f = check_feature(args.feature)
    lw = lane_worktree(session, t, team, args.lane)
    b = args.branch
    if git(ports, t.repo, "rev-parse", "--verify", "-q", f"refs/heads/{b}", check=False).returncode:
        sys.exit(f"no branch '{b}'")
    wid = b.removeprefix("worktree-")
    if git(ports, lw, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        sys.exit(f"{lw} has uncommitted changes; commit them first (or, if they are this squash "
                 f"already staged, run `{t.cmd('accept')} {args.lane} {b} -f {f} -m ... --staged`)")
    if not args.staged:
        r = git(ports, lw, "merge", "--squash", b, check=False)
        if r.returncode:
            git(ports, lw, "reset", "-q", "--merge", check=False)
            sys.exit(f"{b} does not squash cleanly onto {t.prefix + args.lane}; nothing changed.\n"
                     f"{(r.stdout + r.stderr).strip()[-600:]}\nMerge the lane into the lead's branch, "
                     f"settle the conflicts there, then accept again.")
    if not git(ports, lw, "diff", "--cached", "--name-only").stdout.strip():
        sys.exit(f"nothing to accept: {b} is already on {t.prefix + args.lane}")
    body = (args.body.strip() + "\n\n") if args.body else ""
    msg = f"{args.message.strip()}\n\n{body}Request: {f}\nWorktree: {wid}\n{unit_provenance(ports, lw, b)}"
    with scratch_file(ports.files, "commit.msg") as message:
        ports.files.write_text(message, msg, mode=0o600)
        git(ports, lw, "commit", "-q", "-F", message)
    # Earlier leads of this request whose branch this lead merged in (Continuing a request): their work is
    # in this squash, so their branches go now, here and on GitHub (WB1, Bob 2026-10-28).
    tip = out(ports, t.repo, "rev-parse", f"refs/heads/{b}")
    carried = []
    for name in out(ports, t.repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/worktree-*").split():
        if name != b and git(ports, t.repo, "merge-base", "--is-ancestor", f"refs/heads/{name}", tip, check=False).returncode == 0:
            carried.append(name.removeprefix("worktree-"))
    if carried:
        drop_request_branches(session, t, carried, f"carried into {b}", False)
    print(f"accepted {b} into {t.prefix + args.lane} as {out(ports, lw, 'rev-parse', '--short=10', 'HEAD')} "
          f"(Request: {f}, Worktree: {wid}). Next: `{t.cmd('push-up')} {args.lane} -f {f} -m ...`, "
          f"then `{t.cmd('remove-worktree')} {args.lane} {b}`.", file=session.ports.stdout())


def cmd_remove_worktree(session: Session, t, args):
    """Remove a finished request worktree and delete its branch, once its work is on the lane
    (tip, Worktree trailer or content). Refuses otherwise: the work stays."""
    ports = session.ports
    team = Records.load_team(session, t)
    lw = lane_worktree(session, t, team, args.lane)
    lb, b = t.prefix + args.lane, args.branch
    if not b.startswith("worktree-"):
        sys.exit(f"only request worktree branches (worktree-*) are removed this way, not '{b}'")
    if git(ports, t.repo, "rev-parse", "--verify", "-q", f"refs/heads/{b}", check=False).returncode:
        sys.exit(f"no branch '{b}'")
    if not _in_lane(ports, t, lb, b, b.removeprefix("worktree-")):
        sup = getattr(args, "superseded_by", "")
        landed_sup = sup and git(ports, t.repo, "merge-base", "--is-ancestor", sup, lb, check=False).returncode == 0
        if not landed_sup:
            sys.exit(f"{b} has work that is not on {lb}; it stays. Accept it first: "
                     f"`{t.cmd('accept')} {args.lane} {b} -f <feature> -m ...`, or, if a later lead redid this "
                     f"work and that is on {lb}: `{t.cmd('remove-worktree')} {args.lane} {b} --superseded-by <its commit on {lb}>`")
        Output.say_line(session, f"{b}: superseded by {sup}, which is on {lb}")
    wt = _worktree_of(ports, t, b)
    if wt and ports.files.exists(wt):
        if ports.files.resolve(wt) == ports.files.resolve(Path(lw)):
            sys.exit(f"{b} is checked out in the lane's own worktree; not removing it")
        if git(ports, wt, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            sys.exit(f"{wt} has uncommitted changes; they stay, and so does the worktree")
        r = git(ports, t.repo, "worktree", "remove", "--force", wt, check=False)   # --force: untracked build output only
        if r.returncode:
            sys.exit(f"{wt} was left in place: {r.stderr.strip()}")
    git(ports, t.repo, "worktree", "prune", check=False)
    git(ports, t.repo, "branch", "-D", b)
    if t.backup and git(ports, t.repo, "remote", "get-url", "origin", check=False).returncode == 0:
        git(ports, t.repo, "push", "-q", "origin", "--delete", b, check=False)
    print(f"removed {wt or '(no worktree)'} and branch {b}", file=session.ports.stdout())


def cmd_sweep_accepted(session: Session, t, args):
    """One at a time per team (2026-11-04): every push-up and approve starts one in the background, and an
    `xargs codeteam approve` over a set of features started 220 at once (load 416, herdr unreachable). A sweep
    that finds one running leaves a mark and exits; the running one sweeps again while a mark is there."""
    ports = session.ports
    if args.dry_run:
        sweep_landed_worktrees(session, t, Records.load_team(session, t), True, only_lane=args.lane)
        return
    lock_path = Registry.registry_file(t).parent / "sweep-accepted.lock"
    again = Registry.registry_file(t).parent / "sweep-accepted.again"
    token = ports.files.lock(lock_path, timeout=0, mode=0o666)
    if token is None:
        ports.files.touch(again)
        return
    try:
        while True:
            ports.files.remove(again, missing_ok=True)
            sweep_landed_worktrees(session, t, Records.load_team(session, t), False, only_lane="")
            if not ports.files.exists(again):
                break
    finally:
        ports.files.unlock(token)


def start_sweep(ports: RuntimePorts, t, lane=None):
    argv = [ports.python, str(ports.checkout / "bin" / "codeteam"), "sweep-accepted", str(t.manifest)]
    if lane is not None:
        argv.extend(["--lane", lane])
    ports.proc.spawn_detached(argv)
