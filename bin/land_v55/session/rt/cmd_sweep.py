host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def cmd_sweep(args):
    """Remove request worktrees whose work is in the SWT; report the rest once to the SWE."""
    swt = host.os.path.realpath(args.swt)
    porcelain = host.git(swt, "worktree", "list", "--porcelain").stdout
    trees, cur = [], {}
    for line in porcelain.splitlines() + [""]:
        if not line:
            if cur:
                trees.append(cur)
            cur = {}
        else:
            k, _, v = line.partition(" ")
            cur[k] = v
    reported_file = host.Path(host.git(swt, "rev-parse", "--git-dir").stdout.strip())
    if not reported_file.is_absolute():
        reported_file = host.Path(swt) / reported_file
    reported_file = reported_file / "codeteam-sweep-reported"
    reported = set(reported_file.read_text().split()) if reported_file.exists() else set()
    unmerged = []
    for t in trees:
        path = t.get("worktree", "")
        if "/.claude/worktrees/agent-" not in path:
            continue
        wid = host.Path(path).name
        branch = t.get("branch", "").removeprefix("refs/heads/")
        in_swt = bool(host.git(swt, "log", "HEAD", "--format=%H", f"--grep=Worktree: {wid}").stdout.strip())
        no_own_work = branch and host.git(swt, "merge-base", "--is-ancestor", branch, "HEAD", check=False).returncode == 0
        clean = not host.git(path, "status", "--porcelain", check=False).stdout.strip()
        if (in_swt or no_own_work) and clean:
            host.git(swt, "worktree", "remove", path)
            if branch:
                host.git(swt, "branch", "-D", branch, check=False)
            host.log(f"sweep: removed {wid}")
        else:
            unmerged.append(wid)
    new = [w for w in unmerged if w not in reported]
    if new and args.mail:
        inbox = host.mail_dirs(args.mail)[0]
        inbox.mkdir(parents=True, exist_ok=True)
        name = f"_sweep-{int(host.now())}.md"
        (inbox / name).write_text("Request worktrees not yet in the SWT: " + ", ".join(new) + "\n")
        host.log(f"sweep: reported {', '.join(new)}")
    reported_file.write_text("\n".join(sorted(set(unmerged))) + "\n")
    return 0
