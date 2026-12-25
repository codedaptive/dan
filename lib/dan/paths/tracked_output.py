from collections.abc import Callable, Sequence


def tracked_output(folder: str, ls_files: Callable[[str], Sequence[str] | None]) -> bool:
    paths = ls_files(folder)
    return paths is None or any(path == folder or path.startswith(folder + "/") for path in paths)
