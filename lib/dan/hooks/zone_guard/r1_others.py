# Each names where git reads the repository's config, objects or index: GIT_COMMON_DIR holds the config an alias
# comes from, so a commit through one of them writes into the repository it points at.
_R1_ENVS = ("GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_INDEX_FILE")


def r1_others(others, envs):
    """The folders besides git's own that ruling R-1 judges: `others` (the --git-dir, --work-tree, GIT_DIR and
    GIT_WORK_TREE values check_git collected) and the GIT_COMMON_DIR, GIT_OBJECT_DIRECTORY and GIT_INDEX_FILE values
    of `envs`, the command's VAR=value prefix. Only R-1 reads these three; where (orc_git_refusal, zone_ref_move)
    keeps `others` alone."""
    return others + [v for k, v in envs.items() if k in _R1_ENVS]
