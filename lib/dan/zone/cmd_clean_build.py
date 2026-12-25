"""zone-tool clean-build: remove the named build-output folders that hold no tracked file, at any depth."""
import sys
from pathlib import Path

from dan.model.errors import GitError
from dan.zone.usage_error import usage_error


def cmd_clean_build(args, *, ports) -> int:
    """Keep each named folder holding a tracked file, remove the others and print the bytes freed."""
    if not args:
        usage_error("usage: zone-tool clean-build <name>...")
    try:
        root = Path(ports.git.root(str(ports.cwd)))
        kept, doomed = _plan(root, args, ports)
    except GitError as error:
        print(f"clean-build: refused, nothing removed: {str(error).strip()}", file=sys.stderr)
        return 1
    for rel, count in kept:
        print(f"kept {rel}: " + (f"{count} tracked files" if count else "tracked under another letter case"))
    freed = 0
    for rel in doomed:
        try:
            size = _size(root / rel, ports)
            ports.files.remove_tree(root / rel)
        except OSError as error:
            print(f"clean-build: {rel}: {error}", file=sys.stderr)
            return 1
        freed += size
    print(f"clean-build: {freed} bytes freed")
    return 0


def _plan(root, names, ports):
    """The matched folders to keep, each with its tracked-file count, and those to remove."""
    kept, doomed = [], []
    for folder in _matches(root, names, ports):
        rel = folder.relative_to(root).as_posix()
        if ports.git.tracks_top(str(root), rel):
            kept.append((rel, len(ports.git.files(str(root), paths=(rel,)))))
        else:
            doomed.append(rel)
    return kept, doomed


def _matches(root, names, ports):
    """Each folder with one of the names, entering no .git, link, other checkout or matched folder."""
    for parent, folders, _ in ports.files.walk(root):
        own = [name for name in sorted(folders) if name != ".git" and not ports.files.is_link(Path(parent) / name)
               and not ports.files.exists(Path(parent) / name / ".git")]
        matched = [name for name in own if _is_named(Path(parent), name, names, ports)]
        folders[:] = [name for name in own if name not in matched]
        yield from (Path(parent) / name for name in matched)


def _is_named(parent, entry, names, ports):
    """Whether the entry has one of the names, or the disk opens it by one in another letter case."""
    return entry in names or any(
        name.casefold() == entry.casefold() and not ports.files.is_link(parent / name)
        and ports.files.exists(parent / name) and ports.files.same_file(parent / entry, parent / name)
        for name in names)


def _size(folder, ports):
    infos = (ports.files.info(path, follow=False) for path in ports.files.walk_files(folder))
    return sum(info.size for info in infos if info.is_file)
