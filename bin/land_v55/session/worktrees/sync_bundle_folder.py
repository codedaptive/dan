from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _remove(path):
    if path.is_dir() and not path.is_symlink():
        host.shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


def _place(src, path, fill):
    if src.is_dir():
        _remove(path)
        host.shutil.copytree(src, path)
    elif fill:
        path.write_text(fill(src.read_text()))
    else:
        host.shutil.copy2(src, path)


def sync_bundle_folder(sources, folder, old, fill=None):
    """Brings folder to sources (name -> bundle path), touching only names on the old record or in sources, as
    generate.py's sync_folder does: a recorded name is replaced, or removed when the bundle no longer has it; a bundle
    name on disk but off the record is kept and reported, not installed. fill rewrites a file's text as it is placed.
    Returns the names placed, sorted."""
    folder.mkdir(parents=True, exist_ok=True)
    placed = []
    for name in sorted(set(old) | set(sources)):
        path = folder / name
        if name not in sources:
            _remove(path)
        elif name not in old and (path.exists() or path.is_symlink()):
            host.warn(f"{path} is not on the record: kept, not installed")
        else:
            _place(sources[name], path, fill)
            placed.append(name)
    return placed
