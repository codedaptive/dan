"""parse_du: a team's size and its largest worktrees from du's output."""
import os

# The folders of a worktree whose size the disk scan reports (those in model.BUILD_PARTS count as build output).
DISK_PARTS = ("cargo-target", "target", ".build", "node_modules", ".codegraph", "scratchpad")


def parse_du(text, root):
    """`du -k -d N <root>` output -> the team's size and its five largest worktrees. A worktree is a folder under
    root holding a .git (file or folder); du walks into one too, and a folder nested in a listed one is left out here."""
    sizes = {}
    for line in text.splitlines():
        kb, _, path = line.partition("\t")
        if kb.isdigit():
            sizes[path] = int(kb)
    gb = lambda kb: round(kb / 2 ** 20, 2)
    worktrees = []
    for path in sorted(sizes):
        if path != str(root) and os.path.lexists(os.path.join(path, ".git")) \
                and not any(path.startswith(w["path"] + "/") for w in worktrees):
            parts = {p: gb(sizes[f"{path}/{p}"]) for p in DISK_PARTS if f"{path}/{p}" in sizes}
            worktrees.append({"path": path, "size_gb": gb(sizes[path]), "parts": parts})
    worktrees.sort(key=lambda w: -w["size_gb"])
    return {"size_gb": gb(sizes.get(str(root), 0)), "worktrees": worktrees[:5]}
