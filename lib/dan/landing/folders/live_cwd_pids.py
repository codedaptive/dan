from __future__ import annotations

from pathlib import Path

from dan.model.files import record_text
from dan.ports.landing import LandingPorts


def live_cwd_pids(ports: LandingPorts, trees: list[Path]) -> dict[Path, int | None]:
    """Each tree's pid of the first process lsof lists, other than this one, whose working directory is the tree or a
    folder inside it; None when there is none. One lsof run answers for every tree. It sees only processes running at
    the moment it reads."""
    roots = {tree: ports.files.resolve(tree).parts for tree in trees}
    pids: dict[Path, int | None] = dict.fromkeys(trees)
    listed = ports.proc.run(["lsof", "-a", "-d", "cwd", "-F", "pn"], stdin=None, timeout=120)
    pid = None
    for line in record_text(listed.stdout, "strict").splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid != ports.pid:
            cwd = Path(line[1:]).parts
            for tree, root in roots.items():
                if pids[tree] is None and cwd[:len(root)] == root:
                    pids[tree] = pid
    return pids
