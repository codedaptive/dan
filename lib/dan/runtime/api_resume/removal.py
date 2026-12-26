from __future__ import annotations

from dan.runtime.output import Output

from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.activity import _build_dirs
from dan.runtime.api_resume.is_agent_tree import is_agent_tree
from dan.runtime.discard_logged import discard_logged
from dan.runtime.storage import scratch_file


def _remove_wt(session: Session, t, rp, why, dry_run, drop_branch=False, branch="") -> int:
    if is_agent_tree(rp, branch):
        Output.say_line(session, f"  left {Path(rp).name} (agent worktree; the sweep never removes it)")
        return 0
    ports = session.ports
    drop = drop_branch and bool(branch) and not branch.startswith("req/")
    if dry_run:
        Output.say_line(session, f"  would remove {Path(rp).name} ({why}{'; with branch' if drop else ''})")
        return 1
    for d in _build_dirs(ports, Path(rp)):
        discard_logged(ports, d)
    cmd = ["git", "-C", str(t.repo), "worktree", "remove", *(["--force", "--force"] if drop_branch else []), rp]
    r = ports.proc.capture(cmd)
    if r.returncode == 0:
        if drop:
            ports.proc.run(['git', '-C', str(t.repo), 'branch', '-D', branch], stdin=None)
        Output.say_line(session, f"  removed {Path(rp).name} ({why}; {'branch deleted' if drop else 'branch kept'})")
        return 1
    Output.say_line(session, f"  left {Path(rp).name}: {r.stderr.strip()[:120]}")
    return 0


def _has_own_change(ports: RuntimePorts, repo: str, head: str, targets) -> bool:
    """True when head carries a diff of its own beyond some target's merge-base."""
    for _, ref in targets:
        mb = ports.proc.capture(['git', '-C', repo, 'merge-base', head, ref]).stdout.strip()
        if mb and mb != head:
            return True
    return False


def _landed(ports: RuntimePorts, repo: str, head: str, targets) -> str | None:
    """The first target that already holds this commit's own change since it branched, or None.
    Squash-safe: the change counts as landed when its diff reverse-applies cleanly onto the
    target's tree, so it needs no trailer and no ancestry."""
    g = lambda *a: ports.proc.run(["git", "-C", repo, *a], stdin=None)
    for name, ref in targets:
        mb = g("merge-base", head, ref).text().strip()
        if not mb:
            continue
        diff = g("diff", "--binary", mb, head).stdout
        if not diff.strip():
            return name                      # nothing of its own beyond the target
        with scratch_file(ports.files, "index") as idx:
            env = {**ports.env, "GIT_INDEX_FILE": idx}
            if ports.proc.run(['git', '-C', repo, 'read-tree', ref], env=env, stdin=None).returncode:
                continue
            if ports.proc.run(['git', '-C', repo, 'apply', '--cached', '--check', '-R', '-'], stdin=diff, env=env).returncode == 0:
                return name
    return None
