"""_no_git: v1 names repos from their git config files while a Team lists its sessions, so the deck runs
no git."""

from pathlib import Path

from dan.team.entries import regular

from .git_dir import git_dir


def _origin_url(ports, config):
    try:
        lines = ports.files.read_text(Path(config)).splitlines()
    except OSError:
        return None
    section = ""
    for line in map(str.strip, lines):
        if line.startswith("["):
            section = line
        elif section == '[remote "origin"]' and line.startswith("url") and "=" in line:
            return line.split("=", 1)[1].strip()
    return None


def _repo_name_from_config(ports, repo):
    """v1's repo_name_of without `git remote get-url`: the origin url in the repo's config file, else the folder name."""
    common = Path(repo)
    dot = git_dir(ports, repo)
    if dot:
        common = Path(dot)
        pointer = common / "commondir"
        if regular(ports.files, pointer):
            common = ports.files.resolve(common / ports.files.read_text(pointer).strip())
    url = _origin_url(ports, common / "config")
    if url:
        return url.rstrip("/").split("/")[-1].split(":")[-1].removesuffix(".git")
    return common.parent.name if common.name == ".git" else common.name.removesuffix(".git")
