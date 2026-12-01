"""Hash of the code a record stands for: the whole worktree, or only a scope's folders."""
import hashlib
import os
import subprocess

from zone_tool.git import git
from zone_tool.snapshot import snapshot


def code_hash(root, scope=None, snap=None):
    """Hash of the code a record stands for. With no scope, the whole worktree. With a scope (scope_dirs), only
    those folders, the files at the worktree top (not its .md files) and the untracked files under them: a
    change anywhere else does not make the record stale."""
    tree, untracked = snap or snapshot(root)
    h = hashlib.sha256()
    if scope is None:
        h.update(tree.encode())
        files = untracked
    else:
        for entry in scope:
            d, *skip = entry.split("!")
            if skip:
                # the folder's entries one by one, leaving out the excluded children (a Swift package's Rust port)
                listing = subprocess.run(["git", "ls-tree", f"{tree}:{d}"], cwd=root, capture_output=True,
                                         text=True).stdout
                for line in listing.splitlines():
                    meta, name = line.split("\t", 1)
                    if name not in skip:
                        h.update(f"{d}/{name}={meta.split()[2]}\n".encode())
                continue
            obj = subprocess.run(["git", "rev-parse", "-q", "--verify", f"{tree}:{d}"], cwd=root,
                                 capture_output=True, text=True).stdout.strip()
            h.update(f"{d}={obj or 'none'}\n".encode())
        for line in git("ls-tree", tree, cwd=root).splitlines():
            meta, name = line.split("\t", 1)
            if meta.split()[1] == "blob" and not name.endswith(".md"):
                h.update(f"{name}={meta.split()[2]}\n".encode())
        def in_scope(u):
            for entry in scope:
                d, *skip = entry.split("!")
                if u.startswith(d + "/") and not any(u.startswith(f"{d}/{c}/") for c in skip):
                    return True
            return "/" not in u and not u.endswith(".md")
        files = [u for u in untracked if in_scope(u)]
    for rel in files:
        p = root / rel
        if p.is_file():
            h.update(rel.encode())
            h.update(p.read_bytes())
    # Checkouts outside the worktree that the code builds against (fulcrum's ../moot-pin):
    # their commit is part of the code, so moving a pin makes the record stale (2026-10-24). An entry is relative to
    # the worktree top unless absolute or led by `~` (expanded as os.path.expanduser does: `~/` under HOME); the hash keys on the entry as written.
    for rel in os.environ.get("ZONE_KEY_DIRS", "").split(":"):
        if rel.strip():
            head = subprocess.run(["git", "-C", str((root / os.path.expanduser(rel.strip())).resolve()), "rev-parse", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
            h.update(f"{rel.strip()}={head}".encode())
    return h.hexdigest()
