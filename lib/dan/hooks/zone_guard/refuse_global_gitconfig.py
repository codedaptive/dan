import re
from pathlib import Path

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.could_name_config import could_name_config
from dan.hooks.zone_guard.gitconfig_pointers import gitconfig_pointers
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.word_readings import word_readings

_XDG = "XDG_CONFIG_HOME"
_NAMES_XDG = re.compile(r"\$\{?" + _XDG + r"\b")


def _targets(ctx, cwd):
    files = ["~/.gitconfig", "~/.config/git/config", "/etc/gitconfig", "/opt/homebrew/etc/gitconfig",
             "/usr/local/etc/gitconfig"]
    if folder := ctx.env.get(_XDG):
        files.append(str(Path(folder) / "git" / "config"))
    files.extend(gitconfig_pointers(ctx.env))
    return {Path(resolve(ctx, path, cwd or "/").casefold()) for path in files} - {Path("/dev/null")}


def _unplaced(ctx, part, known, paths, how, deleting, tree, suffix):
    if deleting:
        if isinstance(paths, str):
            deny(f"{how} `{part}`: {paths}; the guard cannot rule out a global git config file; write the path out")
        return
    if known is None and _NAMES_XDG.search(part):
        deny(f"{how} `{part}`: ${_XDG} is not a value the guard can read, so this may be a global git config file; "
             "write the path out")
    folder = how in ("tar", "bsdtar", "gtar", "unzip") or (tree and how in ("patch", "curl", "wget"))
    if folder or could_name_config(ctx, part, prefix=suffix is not None):
        reason = f"{paths}; " if isinstance(paths, str) else ""
        deny(f"{how} `{part}`: {reason}the guard cannot rule out a global git config file; write the path out")


def _split_target(prefix, targets, suffix):
    length, extra = suffix
    for target in targets:
        name = str(target)
        if not name.startswith(prefix):
            continue
        if length is None or (len(name) == len(prefix) + length + len(extra) and name.endswith(extra)):
            return True
    return False


def _protected(path, targets, tree, suffix=None):
    if suffix is not None:
        return _split_target(path.casefold(), targets, suffix)
    folded = Path(path.casefold())
    return folded in targets or (tree and any(folded in target.parents for target in targets))


def _contents(ctx, source, dest, targets):
    if not _protected(dest, targets, True):
        return False
    try:
        names = ctx.ports.files.list_folder(source)
    except OSError:
        deny(f"cannot list `{source}`; the guard cannot rule out a global git config file in `{dest}`")
    for name in names:
        if _protected(ctx.ports.files.realpath(Path(dest) / name), targets, ctx.isdir(source / name)):
            return True
    return False


def refuse_global_gitconfig(ctx, word: str, cwd: str | None, how: str, *, deleting: bool = False,
                            tree: bool = False, contents_from: Path | None = None,
                            suffix: tuple[int | None, str] | None = None) -> None:
    if "\0" in word:
        return
    targets = _targets(ctx, cwd)
    for part, known, paths in word_readings(ctx, ctx.expand(word), cwd, git=False, line=ctx.state.TOP_LEVEL_COMMAND):
        if not isinstance(paths, list):
            _unplaced(ctx, part, known, paths, how, deleting, tree, suffix)
            continue
        for path in paths:
            if not _protected(path, targets, tree or deleting, suffix) and not (
                    contents_from and _contents(ctx, contents_from, path, targets)):
                continue
            deny(f"{how} `{word}`: a global git config file; no seat may write it (as git config --global is refused); "
                 "use git config --local KEY VALUE in your clone")
