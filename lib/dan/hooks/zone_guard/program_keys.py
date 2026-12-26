from dan.hooks.session import Session
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.is_program_key import is_program_key
from dan.hooks.zone_guard.program_key import PROGRAM_KEYS
from dan.hooks.zone_guard.read_config import read_config

_ENV = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR",
        "GIT_TERMINAL_PROMPT", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE",
        "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE", "LANG", "TZ"}
_FLAGS = {"--no-pager", "-P", "--no-optional-locks", "--literal-pathspecs"}


def _allowed_globals(args):
    words = ["git", *args]
    _, index = git_options(words, allowed_flags=_FLAGS)
    return index < len(words) and not words[index].startswith("-")


def _command(options, envs):
    if any(name not in _ENV and not name.startswith("LC_") for name in envs):
        return True
    for option, value in options:
        if option not in ("-c", "--config-env"):
            continue
        key = value.partition("=")[0] if option == "-c" else value.rpartition("=")[0]
        if is_program_key(key):
            return True
    return False


def program_keys(ctx: Session, folder: str, args: list[str], options: list[tuple[str, str]],
                 envs: dict[str, str]) -> bool:
    if not _allowed_globals(args) or _command(options, envs):
        return True
    for scope in ("--local", "--worktree"):
        found = read_config(ctx, folder, args, envs, [], [scope, "-z", "--get-regexp", PROGRAM_KEYS])
        if found.returncode != 1:
            return True
    return False
