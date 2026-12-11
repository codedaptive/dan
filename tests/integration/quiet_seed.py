"""Disable background Git maintenance before a seed's first commit or receive.

Repository-local settings travel with copytree copies, keeping transient maintenance
locks out of both the shared seed and its cases. An explicit git directory also
keeps an inherited GIT_DIR from redirecting these writes to the outer repository.
"""
from pathlib import Path
import subprocess


def quiet_seed(repo: Path, *, bare: bool = False) -> None:
    git_dir = repo if bare else repo / ".git"
    for key, value in (("maintenance.auto", "false"), ("gc.auto", "0")):
        subprocess.run(["git", f"--git-dir={git_dir}", "config", "--local", key, value],
                       check=True, capture_output=True, text=True)
