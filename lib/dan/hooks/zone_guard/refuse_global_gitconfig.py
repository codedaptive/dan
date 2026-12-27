import re
from pathlib import Path

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.word_readings import word_readings

_XDG = "XDG_CONFIG_HOME"
_NAMES_XDG = re.compile(r"\$\{?" + _XDG + r"\b")


def _targets(ctx, cwd):
    files = ["~/.gitconfig", "~/.config/git/config", "/etc/gitconfig", "/opt/homebrew/etc/gitconfig",
             "/usr/local/etc/gitconfig"]
    if folder := ctx.env.get(_XDG):
        files.append(str(Path(folder) / "git" / "config"))
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        if path := ctx.env.get(name):
            files.append(path)
    return {resolve(ctx, path, cwd or "/").casefold() for path in files}


def _unplaced(ctx, part, known, paths, how):
    if known is None and _NAMES_XDG.search(part):
        deny(f"{how} `{part}`: ${_XDG} is not a value the guard can read, so this may be a global git config file; "
             "write the path out")
    if known is None or "`" in known or isinstance(paths, str):
        deny(f"{how} `{part}`: the guard cannot rule out a global git config file; write the path out")
    path = Path(known.casefold())
    if path.name in (".gitconfig", "gitconfig") or path.match("git/config"):
        return True
    return any(Path(ctx.env[name]).name.casefold() == path.name for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")
               if ctx.env.get(name))


def refuse_global_gitconfig(ctx, word: str, cwd: str | None, how: str, *, deleting: bool = False) -> None:
    if "\0" in word:
        return
    targets = _targets(ctx, cwd)
    for part, known, paths in word_readings(ctx, ctx.expand(word), cwd, git=False, line=ctx.state.TOP_LEVEL_COMMAND):
        if isinstance(paths, list):
            protected = any(path.casefold() in targets for path in paths)
        else:
            protected = not deleting and _unplaced(ctx, part, known, paths, how)
        if protected:
            deny(f"{how} `{word}`: a global git config file; no seat may write it (as git config --global is refused); "
                 "use git config --local KEY VALUE in your clone")
