from __future__ import annotations

from pathlib import Path

from dan.ports.session import RuntimePorts
from dan.runtime.api_resume.settings import BUILD_DIRS
from dan.runtime.git import worktree_records


def _build_dirs(ports: RuntimePorts, path: Path):
    for name in BUILD_DIRS:
        for d in [path / name, *ports.files.glob(path, f'*/*/{name}'), *ports.files.glob(path, f'*/*/*/{name}'), *ports.files.glob(path, f'*/{name}')]:
            if ports.files.is_dir(d) and not ports.files.is_link(d):
                yield d


def _lane_process(ports: RuntimePorts, t, n) -> bool:
    """A claude process launched for session n. Every launch, v1's or v2's, passes the session's role
    file to claude, so a process holding it is that session. The launch script alone is not enough: it
    execs claude, and v2's scripts live in team/v2/launch (2026-10-29: under v2 every running lane read
    as asleep here and its scratchpad was emptied each hour)."""
    script = t.home / "launch" / f"{n}.sh"
    role = t.home / "roles" / f"{n}.md"
    return any(ports.proc.run(['pgrep', '-f', '--', str(x)], stdin=None).returncode == 0
               for x in (script, f"--append-system-prompt-file {role}"))


def _last_activity(ports: RuntimePorts, path: Path) -> float:
    """Newest of: the HEAD commit, any uncommitted file, and the build folders two levels down (a build adds
    files there)."""
    times = [0.0]
    # Its .git file is written when the worktree is made: a new worktree on an old
    # commit is new, not idle (2026-10-21: three just-made lead worktrees swept).
    try:
        times.append(ports.files.info(path / '.git', follow=False).mtime)
    except OSError:
        pass
    r = ports.proc.capture(['git', '-C', str(path), 'log', '-1', '--format=%ct'])
    if r.stdout.strip().isdigit():
        times.append(float(r.stdout.strip()))
    st = ports.proc.capture(['git', '-C', str(path), 'status', '--porcelain', '--untracked-files=normal']).stdout
    for line in st.splitlines()[:500]:
        f = path / line[3:].split(" -> ")[-1].strip('"')
        try:
            times.append(ports.files.info(f, follow=False).mtime)
        except OSError:
            pass
    for d in _build_dirs(ports, path):
        for x in [d, *ports.files.entries(d)]:
            try:
                times.append(ports.files.info(x, follow=False).mtime)
                if ports.files.is_dir(x) and not ports.files.is_link(x):
                    times += [ports.files.info(y, follow=False).mtime for y in ports.files.entries(x)]
            except OSError:
                pass
    return max(times)


def _someone_inside(ports: RuntimePorts, path: Path) -> bool:
    """A process whose working directory is in this worktree."""
    if ports.state.cwds is None:
        out = ports.proc.capture(['lsof', '-a', '-d', 'cwd', '-Fn']).stdout
        ports.state.cwds = [l[1:] for l in out.splitlines() if l.startswith("n")]
    root = str(ports.files.resolve(path))
    return any(c == root or c.startswith(root + "/") for c in ports.state.cwds)


def refresh_live_cwds(ports: RuntimePorts) -> None:
    """Forget the cached listing of process working directories, so the next _someone_inside lists them
    again; for a long-lived caller that checks once each round."""
    ports.state.cwds = None


def _worktrees(ports: RuntimePorts, repo: Path):
    out = ports.proc.capture(['git', '-C', str(repo), 'worktree', 'list', '--porcelain']).stdout
    return worktree_records(out)


def _unit_open(team, branch) -> bool:
    """A unit worktree's branch (unit/<lane>/<feature>) whose feature is not approved: its work is still
    going on, maybe by a lead that is a subagent of the coordinator. Such a process's working directory is
    the coordinator's, so _someone_inside cannot see it, and a unit cut from the lane tip has no commit of
    its own until the lead's first one, so it looks landed (CW3 again, tooling 2026-10-28). Only approval
    (retire_approved) or `codeteam retire` removes it."""
    if not branch.startswith("unit/"):
        return False
    f = branch.rsplit("/", 1)[-1]
    return not team.get("features", {}).get(f, {}).get("approved")
