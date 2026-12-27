from dan.hooks.zone_guard.orc_git_paths import orc_git_paths
from dan.hooks.zone_guard.path_args import path_args


def git_write_words(sub: str, rest: list[str]) -> list[str]:
    if sub in ("restore", "checkout"):
        return orc_git_paths(sub, rest)
    if sub in ("add", "rm", "mv"):
        return rest[rest.index("--") + 1:] if "--" in rest else path_args(rest)
    return []
