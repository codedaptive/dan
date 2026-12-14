"""_no_git: v1 names repos from their git config files while a Team lists its sessions, so the deck runs
no git."""
import contextlib
from pathlib import Path

from codeteam2.program import v1
from .git_dir import git_dir


def _origin_url(config):
    try:
        lines = Path(config).read_text().splitlines()
    except OSError:
        return None
    section = ""
    for line in map(str.strip, lines):
        if line.startswith("["):
            section = line
        elif section == '[remote "origin"]' and line.startswith("url") and "=" in line:
            return line.split("=", 1)[1].strip()
    return None


def _repo_name_from_config(repo):
    """v1's repo_name_of without `git remote get-url`: the origin url in the repo's config file, else the folder name."""
    common = Path(repo)
    dot = git_dir(repo)
    if dot:
        common = Path(dot)
        pointer = common / "commondir"
        if pointer.is_file():
            common = (common / pointer.read_text().strip()).resolve()
    url = _origin_url(common / "config")
    if url:
        return url.rstrip("/").split("/")[-1].split(":")[-1].removesuffix(".git")
    return common.parent.name if common.name == ".git" else common.name.removesuffix(".git")


@contextlib.contextmanager
def _no_git():
    """While a Team lists its sessions, v1 names repos from the config file: its own lookup runs git, and the
    deck runs no git command."""
    saved = v1.repo_name_of
    v1.repo_name_of = _repo_name_from_config
    try:
        yield
    finally:
        v1.repo_name_of = saved
