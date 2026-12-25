from collections.abc import Callable, Sequence


def tracked_output(folder: str, ls_files: Callable[[str], Sequence[str] | None]) -> bool:
    paths = ls_files(folder)
    root = folder.casefold()
    return paths is None or any((path.casefold() + "/").startswith(root + "/") for path in paths)
