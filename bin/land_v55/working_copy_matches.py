from __future__ import annotations

from itertools import takewhile
from pathlib import Path, PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def working_copy_matches(team: Team, rec: dict, own: list[str]) -> list[str]:
    """The files on the request folder's disk (rec["tree"]) that a glob entry (* ? [) of own or of the zone's owned
    test entries (owns entries with a "tests" path part) matches, as owned_glob_matches matches, leaving out every
    untracked file git ignores in the folder. jj tracks nothing outside a folder's sparse set, so a file made there
    under an owned glob is in no commit's file list; this finds it on disk. Each glob is walked from its fixed leading folder one path
    part at a time, keeping only the entries its leading parts match, so a folder the globs do not reach is never
    read. A record with no tree on disk, or history "ccwuji" (ccwuji folders are not jj workspaces), gives none."""
    root = Path(rec["tree"])
    if not root.is_dir() or host.codeteam_jj.history() == "ccwuji":
        return []
    tests = [p for p in team.zones.get(rec["zone"], []) if "tests" in PurePosixPath(p).parts]
    globs = [p for p in dict.fromkeys([*own, *tests]) if any(ch in p for ch in "*?[")]
    found = list(dict.fromkeys(path for glob in globs for path in _glob_files(root, glob)))
    return _not_ignored(root, found) if found else []


def _glob_files(root: Path, glob: str) -> list[str]:
    """The files under root that glob matches, read level by level from its fixed leading folder."""
    parts = glob.split("/")
    fixed = list(takewhile(lambda part: not any(ch in part for ch in "*?["), parts))
    base = root.joinpath(*fixed)
    level = [base] if base.is_dir() else []
    for depth in range(len(fixed) + 1, len(parts) + 1):
        entries = [entry.relative_to(root).as_posix() for folder in level for entry in folder.iterdir()]
        matched = host.owned_glob_matches(["/".join(parts[:depth])], entries)
        last = depth == len(parts)
        level = [root / m for m in matched if ((root / m).is_file() if last else (root / m).is_dir())]
    return [path.relative_to(root).as_posix() for path in level]


def _not_ignored(root: Path, paths: list[str]) -> list[str]:
    """paths without those git ignores in root, a colocated git worktree. check-ignore exits 1 when it ignores none.
    --stdin -z reads the paths NUL-separated and prints each ignored one unquoted and NUL-terminated, so every name,
    whatever characters it holds, matches its entry."""
    result = host.subprocess.run(["git", "-C", str(root), "check-ignore", "--stdin", "-z"], input="\0".join(paths),
                                 capture_output=True, text=True)
    if result.returncode > 1:
        host.die(f"git check-ignore failed in {root}:\n{result.stderr}")
    ignored = set(result.stdout.split("\0"))
    return [path for path in paths if path not in ignored]
