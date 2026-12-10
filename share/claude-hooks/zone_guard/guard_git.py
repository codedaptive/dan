"""guard_git: one git call the zone guard makes in a worktree it judges, hardened against the hook's environment."""
import os
import subprocess
from pathlib import Path


def guard_git(root: Path, *args: str, text: bool = True) -> str | bytes | None:
    """git's output in root (str, or bytes when text is False), or None when it exits non-zero. No GIT_* variable of
    the hook's environment reaches git, so a GIT_DIR or GIT_INDEX_FILE there cannot point it at another repository or
    index; GIT_CEILING_DIRECTORIES stops git's search at root, so a folder without its own .git never answers for a
    repository above it; GIT_LITERAL_PATHSPECS reads every pathspec as the path it names (no glob, no magic); and
    --no-optional-locks keeps a read from taking the index lock a running command may hold."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CEILING_DIRECTORIES=str(root.parent), GIT_LITERAL_PATHSPECS="1")
    run = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, stdin=subprocess.DEVNULL,
                         capture_output=True, text=text, env=env)
    return run.stdout if run.returncode == 0 else None
