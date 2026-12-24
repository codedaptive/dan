from dan.hooks.zone_guard.ref_name import ref_name
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def prior_ref(word: str) -> bool:
    """Whether `word`, already found to move a guarded ref, names a branch of the frozen prior line."""
    name = ref_name(word)
    branch = name.removeprefix("refs/heads/").removeprefix("heads/")
    return branch.startswith("prior-") and "[" not in name and not shell_rewrites(word)
