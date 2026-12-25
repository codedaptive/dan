"""zone-tool clean-build: remove the build-output folders that hold no tracked file, at any depth."""
import sys
from pathlib import Path

from dan.model.errors import GitError
from dan.paths.build_output_dirs import BUILD_OUTPUT_DIRS
from dan.paths.tracked_output import tracked_output
from dan.zone.usage_error import usage_error


def cmd_clean_build(args, *, ports) -> int:
    """Keep each build-output folder holding a tracked file, remove the others and print the bytes freed."""
    if args:
        usage_error("usage: zone-tool clean-build")
    try:
        root = Path(ports.git.root(str(ports.cwd)))
    except GitError as error:
        return _refuse(str(error).strip())
    rels = [folder.relative_to(root).as_posix() for folder in _matches(root, ports)]
    listings = {rel: _listing(root, rel, ports) for rel in rels}
    for rel, listing in listings.items():
        if listing is None:
            return _refuse(f"git cannot list the tracked files of {rel}")
    freed = 0
    for rel in rels:
        if tracked_output(rel, listings.get):
            print(f"kept {rel}: {len(listings[rel])} tracked files")
            continue
        try:
            size = _size(root / rel, ports)
            ports.files.remove_tree(root / rel)
        except OSError as error:
            print(f"clean-build: {rel}: {error}", file=sys.stderr)
            return 1
        freed += size
    print(f"clean-build: {freed} bytes freed")
    return 0


def _refuse(reason):
    print(f"clean-build: refused, nothing removed: {reason}", file=sys.stderr)
    return 1


def _listing(root, rel, ports):
    """The tracked paths at or under rel in any letter case, or None when git cannot list them."""
    try:
        return ports.git.files(str(root), paths=[":(icase,literal)" + rel])
    except GitError:
        return None


def _matches(root, ports):
    """Each folder with a build-output name, entering no .git, link, other checkout or matched folder."""
    for parent, folders, _ in ports.files.walk(root):
        own = [name for name in sorted(folders) if name != ".git" and not ports.files.is_link(Path(parent) / name)
               and not ports.files.exists(Path(parent) / name / ".git")]
        matched = [name for name in own if _is_named(Path(parent), name, ports)]
        folders[:] = [name for name in own if name not in matched]
        yield from (Path(parent) / name for name in matched)


def _is_named(parent, entry, ports):
    """Whether the entry has a build-output name, or the disk opens it by one in another letter case."""
    return entry in BUILD_OUTPUT_DIRS or any(
        name.casefold() == entry.casefold() and not ports.files.is_link(parent / name)
        and ports.files.exists(parent / name) and ports.files.same_file(parent / entry, parent / name)
        for name in BUILD_OUTPUT_DIRS)


def _size(folder, ports):
    infos = (ports.files.info(path, follow=False) for path in ports.files.walk_files(folder))
    return sum(info.size for info in infos if info.is_file)
