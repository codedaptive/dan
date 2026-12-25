import os

from dan.paths.zone_clean_argv import zone_clean_argv


def completion_clean_argv(folder: str | os.PathLike[str], home: str | os.PathLike[str],
                          root_makefile: bool) -> list[str]:
    if root_makefile:
        return ["make", "--no-print-directory", "-C", os.fspath(folder), "clean"]
    return zone_clean_argv(folder, home)
