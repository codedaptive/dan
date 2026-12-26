from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_REPOSITORY_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")
_REPOSITORY_OPTIONS = ("--git-dir", "--work-tree")


def line_folder(given: list[str], envs: dict[str, str], folder: str | None) -> str | None:
    if any(name in envs for name in _REPOSITORY_VARIABLES):
        return None
    if any(word.partition("=")[0] in _REPOSITORY_OPTIONS for word in given):
        return None
    if any(word == "-C" and shell_rewrites(value) for word, value in zip(given, given[1:])):
        return None
    return folder
