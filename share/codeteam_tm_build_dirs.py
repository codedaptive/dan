"""build_dirs: the build output folders that exist in a work tree, for codeteam_tm.build_dirs."""
from __future__ import annotations

host: object  # a live view of share/codeteam_tm.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_tm's behalf


def build_dirs(tree: host.Path) -> list[host.Path]:
    """The build output folders that exist in a work tree: ROOT_DIRS at its root, and .build, target and node_modules
    beside each Package.swift, Cargo.toml and package.json git tracks there."""
    tree = host.Path(tree)
    found = {tree / d for d in host.ROOT_DIRS}
    try:
        r = host.subprocess.run(["git", "-C", str(tree), "ls-files", "-z", "--",
                                 *(f":(glob)**/{m}" for m in host.BESIDE)],
                                capture_output=True, text=True, timeout=60)
        names = r.stdout.split("\0") if r.returncode == 0 else []
    except (OSError, host.subprocess.SubprocessError):
        names = []
    for name in filter(None, names):
        p = host.Path(name)
        found.add(tree / p.parent / host.BESIDE[p.name])
    return sorted(p for p in found if p.is_dir() and not p.is_symlink())
