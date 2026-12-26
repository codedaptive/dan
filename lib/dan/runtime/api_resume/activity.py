from __future__ import annotations

from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.session import RuntimePorts
from dan.runtime.api_resume.settings import BUILD_DIRS
from dan.runtime.git import worktree_records

PROBE_TIMEOUT_S = 10


class _CwdsUnknown(list):
    pass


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


def _activity_read(ports: RuntimePorts, path: Path) -> float | None:
    """The time _last_activity describes, or None when a git read times out or fails to start."""
    times = [0.0]
    try:
        times.append(ports.files.info(path / '.git', follow=False).mtime)
    except OSError:
        pass
    try:
        head = ports.proc.run(['git', '-C', str(path), 'log', '-1', '--format=%ct'], stdin=None,
                              timeout=PROBE_TIMEOUT_S).text().strip()
        st = ports.proc.run(['git', '-C', str(path), 'status', '--porcelain', '--untracked-files=normal'], stdin=None,
                            timeout=PROBE_TIMEOUT_S).text()
    except ProcessError as e:
        print(f"activity unknown in {path}: {e}", file=ports.stderr())
        return None
    if head.isdigit():
        times.append(float(head))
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


def _last_activity(ports: RuntimePorts, path: Path) -> float:
    """Newest of: the worktree's .git file, the HEAD commit, any uncommitted file, and the build folders two levels
    down (a build adds files there). Unknown activity reads as now, so the tree is never taken for idle."""
    activity = _activity_read(ports, path)
    return ports.clock.now() if activity is None else activity


def _someone_inside(ports: RuntimePorts, path: Path) -> bool:
    """A process whose working directory is in this worktree. An lsof that times out or fails to start leaves the
    listing unknown until the next refresh: every call until then answers True (someone may be inside) and starts no
    second lsof."""
    if ports.state.cwds is None:
        try:
            out = ports.proc.run(['lsof', '-a', '-d', 'cwd', '-Fn'], stdin=None, timeout=PROBE_TIMEOUT_S).text()
            ports.state.cwds = [l[1:] for l in out.splitlines() if l.startswith("n")]
        except ProcessError as e:
            print(f"process cwds unknown until the next round: {e}", file=ports.stderr())
            ports.state.cwds = _CwdsUnknown()
    if isinstance(ports.state.cwds, _CwdsUnknown):
        return True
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
    if not branch.startswith("unit/"):
        return False
    f = branch.rsplit("/", 1)[-1]
    return not team.get("features", {}).get(f, {}).get("approved")
