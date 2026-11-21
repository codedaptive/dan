from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_accept(t: Team, args):
    """A lane's accept step (2026-10-24): squash a finished request worktree's branch into the
    lane's standing worktree and commit it with the trailers `Request: <feature>` and
    `Worktree: <id>`. Lanes ran this as plain git, and auto mode's classifier refused it;
    as a codeteam command it is pre-approved."""
    team = host.load_team(t)
    f = host.check_feature(args.feature)
    lw = host.lane_worktree(t, team, args.lane)
    b = args.branch
    if host.git(t.repo, "rev-parse", "--verify", "-q", f"refs/heads/{b}", check=False).returncode:
        host.sys.exit(f"no branch '{b}'")
    wid = b.removeprefix("worktree-")
    if host.git(lw, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        host.sys.exit(f"{lw} has uncommitted changes; commit them first (or, if they are this squash "
                 f"already staged, run `{t.cmd('accept')} {args.lane} {b} -f {f} -m ... --staged`)")
    if not args.staged:
        r = host.git(lw, "merge", "--squash", b, check=False)
        if r.returncode:
            host.git(lw, "reset", "-q", "--merge", check=False)
            host.sys.exit(f"{b} does not squash cleanly onto {t.prefix + args.lane}; nothing changed.\n"
                     f"{(r.stdout + r.stderr).strip()[-600:]}\nMerge the lane into the lead's branch, "
                     f"settle the conflicts there, then accept again.")
    if not host.git(lw, "diff", "--cached", "--name-only").stdout.strip():
        host.sys.exit(f"nothing to accept: {b} is already on {t.prefix + args.lane}")
    body = (args.body.strip() + "\n\n") if args.body else ""
    msg = f"{args.message.strip()}\n\n{body}Request: {f}\nWorktree: {wid}\n{host.unit_provenance(lw, b)}"
    with host.tempfile.NamedTemporaryFile("w", delete=False, suffix=".msg") as fh:
        fh.write(msg)
    try:
        host.git(lw, "commit", "-q", "-F", fh.name)
    finally:
        host.os.unlink(fh.name)
    # Earlier leads of this request whose branch this lead merged in (Continuing a request): their work is
    # in this squash, so their branches go now, here and on GitHub (WB1, Bob 2026-10-28).
    tip = host.out(t.repo, "rev-parse", f"refs/heads/{b}")
    carried = []
    for name in host.out(t.repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/worktree-*").split():
        if name != b and host.git(t.repo, "merge-base", "--is-ancestor", f"refs/heads/{name}", tip, check=False).returncode == 0:
            carried.append(name.removeprefix("worktree-"))
    if carried:
        host.drop_request_branches(t, carried, f"carried into {b}", False)
    print(f"accepted {b} into {t.prefix + args.lane} as {host.out(lw, 'rev-parse', '--short=10', 'HEAD')} "
          f"(Request: {f}, Worktree: {wid}). Next: `{t.cmd('push-up')} {args.lane} -f {f} -m ...`, "
          f"then `{t.cmd('remove-worktree')} {args.lane} {b}`.")
