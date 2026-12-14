"""Read the cone's root files for the shared request-folder widen rule."""
from pathlib import Path

from dan.paths import sparse


def uncovered_paths(tree, paths, have, recorded, *, recorded_folders=True) -> list[str]:
    """Wuji records folder cuts. Landing passes recorded_folders=False for its exact work order paths."""
    candidates = sparse.normalized_paths(paths)
    known = set(sparse.normalized_paths(recorded))
    root_files = {path for path in candidates if "/" not in path and path in known and path not in have
                  and "." not in have and (Path(tree) / path).is_file()}
    return sparse.uncovered_paths(candidates, have, known, root_files, recorded_folders=recorded_folders)
