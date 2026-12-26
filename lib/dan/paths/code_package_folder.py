from pathlib import Path

PACKAGE_MARKERS = ("Cargo.toml", "Package.swift", "pyproject.toml")


def code_package_folder(files, path: str | Path, repo_root: str | Path) -> Path | None:
    real = Path(files.realpath(path))
    root = Path(files.realpath(repo_root))
    if real == root or root not in real.parents:
        return None
    if real.name in PACKAGE_MARKERS and real.parent != root:
        return real.parent
    for folder in [real, *real.parents]:
        if folder == root:
            return None
        for marker in PACKAGE_MARKERS:
            try:
                if files.info(folder / marker).is_file:
                    return folder
            except OSError:
                continue
    return None
