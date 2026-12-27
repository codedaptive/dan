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
    names = {".gitconfig", "gitconfig", "config"}
    for key in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        if value := ctx.env.get(key):
            names.add(Path(value).name.casefold())
    name = Path(part).name.casefold()
    suffix = re.split(r"\$[a-z_][a-z_0-9]*|\$[0-9]+|[$`*?\[\]{}]", name)[-1]
    possible = name in names if suffix == name else any(target.endswith(suffix) for target in names)
    if possible:
        reason = f"{paths}; " if isinstance(paths, str) else ""
        deny(f"{how} `{part}`: {reason}the guard cannot rule out a global git config file; write the path out")


def refuse_global_gitconfig(ctx, word: str, cwd: str | None, how: str, *, deleting: bool = False) -> None:
    if "\0" in word:
        return
    targets = _targets(ctx, cwd)
    for part, known, paths in word_readings(ctx, ctx.expand(word), cwd, git=False, line=ctx.state.TOP_LEVEL_COMMAND):
        if not isinstance(paths, list):
            if not deleting:
                _unplaced(ctx, part, known, paths, how)
            continue
        if any(path.casefold() in targets for path in paths):
            deny(f"{how} `{word}`: a global git config file; no seat may write it (as git config --global is refused); "
                 "use git config --local KEY VALUE in your clone")
