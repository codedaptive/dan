from pathlib import PurePosixPath

from dan.paths.build_output import BUILD_OUTPUT_DIRS


def is_build_output(git, repo: str, rel: str) -> bool:
    return PurePosixPath(rel).name in BUILD_OUTPUT_DIRS and not git.files(repo, paths=(rel,), literal=True)
