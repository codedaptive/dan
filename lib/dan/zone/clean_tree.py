import sys
from collections.abc import Callable
from pathlib import Path

from dan.model.errors import FileError, GitError
from dan.paths.build_output import BUILD_OUTPUT_DIRS
from dan.paths.is_build_output import is_build_output
from dan.ports.files import Files
from dan.zone.ports import Ports
from dan.zone.refused_text import refused_text


def _refuse(reason: str) -> int:
    print(f"zone-clean: {refused_text(reason)}", file=sys.stderr)
    return 2


def _outputs(ports: Ports, root: str) -> tuple[list[Path], list[Path]]:
    files = ports.files
    remove = []
    keep = []
    for parent, dirs, _ in files.walk(root):
        descend = []
        for name in dirs:
            folder = Path(parent) / name
            if name == ".git" or files.is_link(folder):
                continue
            if name in BUILD_OUTPUT_DIRS:
                relative = folder.relative_to(root)
                if is_build_output(ports.git, root, relative.as_posix()):
                    remove.append(folder)
                    continue
                keep.append(relative)
            descend.append(name)
        dirs[:] = descend
    return remove, keep


def clean_tree(root: str | None,
               folder_bytes: Callable[[Files, list[Path]], dict[str, int]], *, ports: Ports) -> int:
    if not root:
        return _refuse("zone root is empty")
    resolved = ports.files.resolve(root)
    if resolved == Path("/"):
        return _refuse("zone root is the filesystem root")
    if resolved != Path(root):
        return _refuse(f"{root} is not a resolved path")
    try:
        if ports.git.root(root) != str(resolved):
            return _refuse(f"{root} is not the top of a git worktree")
        if ports.git.root(str(ports.cwd)) != str(resolved):
            return _refuse(f"{root} is not the checkout zone-tool runs in ({ports.cwd})")
        folders, kept = _outputs(ports, root)
    except GitError as error:
        return _refuse(str(error))

    for relative in kept:
        print(f"zone-clean: kept {relative} (holds tracked files)")
    sizes = folder_bytes(ports.files, folders)
    total = 0
    exit_code = 0
    for folder in folders:
        size = sizes[str(folder)]
        try:
            ports.files.remove_tree(folder)
        except FileError as error:
            print(f"zone-clean: could not remove {folder.relative_to(resolved)}: {error}", file=sys.stderr)
            exit_code = 1
            continue
        total += size
        print(f"zone-clean: removed {folder.relative_to(resolved)} ({size} bytes)")
    print(f"zone-clean: freed {total} bytes")
    return exit_code
