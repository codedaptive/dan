"""Whether a DIR names the repo root itself (is_repo_root)."""
import os
from pathlib import Path


def is_repo_root(root: Path, target: str) -> bool:
    """Whether target, read from root with a leading ~ as HOME, resolves to root itself: `.`, `./`, root's absolute
    path or a ~ form of it. One test for whole_set_refused and ccjin_selector, so a DIR the selector reads as the
    lane's whole set is one the request-folder refusal refuses."""
    return os.path.realpath(os.path.join(root, os.path.expanduser(target))) == os.path.realpath(root)
