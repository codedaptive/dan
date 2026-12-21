import re

from dan.hooks.session import Session
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_KEYS = (r"^(core\.(hookspath|fsmonitor|editor|sshcommand|askpass|gitproxy|alternaterefscommand)|"
         r"sequence\.editor|ssh\.variant|gpg\..*|(commit|push)\.gpgsign|filter\..*\.(clean|smudge|process)|"
         r"diff\.(external|.*\.(textconv|command))|credential\.(.*\.)?helper|protocol\..*\.allow|"
         r"trailer\..*\.(command|cmd)|push\.recursesubmodules|remote\..*\.(uploadpack|receivepack)|"
         r"include\.path|includeif\..*\.path)$")
_ENV = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR",
        "GIT_TERMINAL_PROMPT", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE",
        "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE", "LANG", "TZ"}
_VALUES = {"-C", "-c", "--config-env", "--git-dir", "--work-tree"}
_FLAGS = {"--no-pager", "-P", "--no-optional-locks", "--literal-pathspecs"}


def _allowed_globals(args):
    words = iter(args)
    for word in words:
        if not word.startswith("-"):
            return True
        if word in _FLAGS:
            continue
        option, glued, _ = word.partition("=")
        if option not in _VALUES:
            return False
        if not glued:
            next(words, None)
    return False


def _command(options, envs):
    if any(name not in _ENV and not name.startswith("LC_") for name in envs):
        return True
    for option, value in options:
        if option not in ("-c", "--config-env"):
            continue
        key = value.partition("=")[0] if option == "-c" else value.rpartition("=")[0]
        if shell_rewrites(key) or re.fullmatch(_KEYS, key.strip(), re.IGNORECASE):
            return True
    return False


def program_keys(ctx: Session, folder: str, args: list[str], options: list[tuple[str, str]],
                 envs: dict[str, str]) -> bool:
    if not _allowed_globals(args) or _command(options, envs):
        return True
    for scope in ("--local", "--worktree"):
        found = read_config(ctx, folder, args, envs, [], [scope, "-z", "--get-regexp", _KEYS])
        if found.returncode != 1:
            return True
    return False
