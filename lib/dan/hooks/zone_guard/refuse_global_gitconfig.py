import re
from string import Template

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.word_readings import word_readings

_XDG = "XDG_CONFIG_HOME"
_NAMES_XDG = re.compile(r"\$\{?" + _XDG + r"\b")


def refuse_global_gitconfig(ctx, word: str, cwd: str | None, how: str) -> None:
    if "\0" in word:
        return
    folder = ctx.env.get(_XDG)
    files = ["~/.gitconfig", "~/.config/git/config", *([f"{folder}/git/config"] if folder else [])]
    targets = {resolve(ctx, path, cwd or "/").casefold() for path in files}
    given = {} if folder is None else {_XDG: folder}
    for part, known, paths in word_readings(ctx, ctx.expand(Template(word).safe_substitute(given)), cwd, git=False):
        if known is None and _NAMES_XDG.search(part):
            deny(f"{how} `{word}`: ${_XDG} is not a value the guard can read, so this may be a global git config file; "
                 "write the path out")
        if isinstance(paths, list) and any(path.casefold() in targets for path in paths):
            deny(f"{how} `{word}`: a global git config file; no seat may write it (as git config --global is refused); "
                 "use git config --local KEY VALUE in your clone")
