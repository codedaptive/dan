from pathlib import Path


def real_rel(path: Path, rel: str, *, ports) -> tuple[Path, str]:
    tree = Path(*path.parts[:len(path.parts) - len(Path(rel).parts)])
    try:
        real_path, real_tree = ports.files.resolve(path), ports.files.resolve(tree)
    except OSError:
        return path, rel
    if not real_path.is_relative_to(real_tree):
        return path, rel
    real = real_path.relative_to(real_tree).as_posix()
    return tree / real, real
