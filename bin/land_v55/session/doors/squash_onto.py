from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def squash_onto(t, src_wt, branch, msg):
    """One commit on top of `branch` with the tree of src_wt's HEAD, which must
    already contain `branch`. Moves `branch` (inside its own checkout when it has
    one) and returns the new commit."""
    if host.git(src_wt, "merge-base", "--is-ancestor", branch, "HEAD", check=False).returncode:
        return None
    old = host.out(t.repo, "rev-parse", branch)
    tree = host.out(src_wt, "rev-parse", "HEAD^{tree}")
    if tree == host.out(t.repo, "rev-parse", f"{old}^{{tree}}"):
        host.sys.exit(f"nothing to move: the files already match {branch}")
    if t.gate:
        # commit-tree runs no hook, so the team's gates judge what lands here (HK2).
        # After the pull-down check above, so the source's current gate scripts run.
        cmd = t.gate.format(target=branch)
        r = host.subprocess.run(cmd, shell=True, cwd=src_wt, capture_output=True, text=True)
        if r.returncode:
            tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
            host.sys.exit(f"gates refused the move to {branch} (`{cmd}` exit {r.returncode}):\n{tail}")
    new = host.commit_tree(t.repo, tree, [old], msg)
    host.move_branch(t.repo, branch, new, old)
    return new
