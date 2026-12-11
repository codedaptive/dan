"""live_cwd_pid: a running process, other than this one, whose working directory is inside a folder."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def live_cwd_pid(tree: Path) -> int | None:
    """The pid of the first process lsof lists, other than this one, whose working directory is tree or a folder
    inside it; None when there is none. It sees only processes running at the moment it reads: a lead with
    no command running in the folder then is not seen, since its session keeps its own working directory. An OSError (no lsof) or subprocess.TimeoutExpired is raised to the
    caller."""
    root = tree.resolve().parts
    listed = host.subprocess.run(["lsof", "-a", "-d", "cwd", "-F", "pn"], capture_output=True, text=True,
                                 check=False, timeout=120)
    pid = None
    for line in listed.stdout.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid != host.os.getpid() \
                and host.Path(line[1:]).parts[:len(root)] == root:
            return pid
    return None
