"""Hash of the code a record stands for: the whole worktree, or only a scope's folders."""
import hashlib

from dan.model.errors import GitError
from dan.zone.snapshot import snapshot
from dan.zone.storage import is_file


def code_hash(root, scope=None, snap=None, *, ports):
    """Hash of the code a record stands for. With no scope, the whole worktree. With a scope (scope_dirs), only
    those folders, the files at the worktree top (not its .md files) and the untracked files under them: a
    change anywhere else does not make the record stale."""
    tree, untracked = snap or snapshot(root, ports=ports)
    h = hashlib.sha256()
    if scope is None:
        h.update(tree.encode())
        files = untracked
    else:
        for entry in scope:
            d, *skip = entry.split("!")
            if skip:
                # the folder's entries one by one, leaving out the excluded children (a Swift package's Rust port)
                try:
                    entries = ports.git.tree(str(root), f"{tree}:{d}", recursive=False)
                except GitError:
                    continue
                for name, entry in entries.items():
                    if name not in skip:
                        h.update(f"{d}/{name}={entry.oid}\n".encode())
                continue
            try:
                obj = ports.git.resolve(str(root), f"{tree}:{d}")
            except GitError:
                obj = "none"
            h.update(f"{d}={obj}\n".encode())
        for name, entry in ports.git.tree(str(root), tree, recursive=False).items():
            if entry.kind == "blob" and not name.endswith(".md"):
                h.update(f"{name}={entry.oid}\n".encode())
        def in_scope(u):
            for entry in scope:
                d, *skip = entry.split("!")
                if u.startswith(d + "/") and not any(u.startswith(f"{d}/{c}/") for c in skip):
                    return True
            return "/" not in u and not u.endswith(".md")
        files = [u for u in untracked if in_scope(u)]
    for rel in files:
        p = root / rel
        if is_file(p, ports=ports):
            h.update(rel.encode())
            h.update(ports.files.read_bytes(p))
    # Checkouts outside the worktree that the code builds against (fulcrum's ../moot-pin):
    # their commit is part of the code, so moving a pin makes the record stale (2026-10-24). An entry is relative to
    # the worktree top unless absolute or led by `~` (expanded as os.path.expanduser does: `~/` under HOME); the hash keys on the entry as written.
    for rel in ports.env.get("ZONE_KEY_DIRS", "").split(":"):
        if rel.strip():
            try:
                head = ports.git.resolve(str(ports.files.resolve(root / ports.expand(rel.strip()))))
            except GitError:
                head = ""
            h.update(f"{rel.strip()}={head}".encode())
    return h.hexdigest()
