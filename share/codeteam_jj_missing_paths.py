"""missing_paths: the paths a sparse set lacks, for codeteam_jj.missing_paths."""


def missing_paths(paths, have) -> tuple[str, ...]:
    """Each of paths stripped of surrounding whitespace and trailing "/" characters, in order, that is not in have."""
    return tuple(p for p in (path.strip().rstrip("/") for path in paths) if p not in have)
