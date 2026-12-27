from pathlib import Path

from dan.hooks.zone_guard.copy_destination import copy_destination
from dan.hooks.zone_guard.copy_operands import copy_operands
from dan.hooks.zone_guard.dd_outputs import dd_outputs
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.zone_guard.sed_perl_inplace_files import sed_perl_inplace_files
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.split_rsync_writes import split_rsync_writes
from dan.hooks.zone_guard.spread_words import spread_words
from dan.hooks.zone_guard.word_readings import word_readings

_DELETIONS = ("rm", "rmdir", "unlink")


def _folders(ctx, dest, cwd):
    for _, known, paths in word_readings(ctx, ctx.expand(dest), cwd, git=False, line=ctx.state.TOP_LEVEL_COMMAND):
        if isinstance(paths, list):
            for path in paths:
                if known.endswith("/") or ctx.isdir(path):
                    yield Path(path)
        elif known and cwd is None:
            yield Path(known)


def _landings(ctx, cmd, sources, folder, cwd):
    for src in spread_words(ctx, sources, cwd):
        name = Path(session_value(ctx, src, ctx.state.TOP_LEVEL_COMMAND) or src).name
        refuse_global_gitconfig(ctx, str(folder / name), cwd, f"{cmd} into")


def _copy(ctx, cmd, args, cwd):
    for option, path in split_rsync_writes(cmd, args)[0]:
        refuse_global_gitconfig(ctx, path, cwd, f"{cmd} {option}")
    words = copy_operands(cmd, args)
    dest = copy_destination(cmd, words)
    if dest is None or "\0" in dest:
        return
    if len(words) == 1 and cmd in ("ln", "rsync"):
        if cmd == "ln":
            _landings(ctx, cmd, words, Path("."), cwd)
        return
    if cmd == "mv":
        for src in words[:-1]:
            refuse_global_gitconfig(ctx, src, cwd, "moving")
    refuse_global_gitconfig(ctx, dest, cwd, f"{cmd} into")
    for folder in _folders(ctx, dest, cwd):
        _landings(ctx, cmd, words[:-1], folder, cwd)


def refuse_config_file_writes(ctx, cmd: str, args: list[str], cwd: str | None) -> None:
    if cmd in ("cp", "mv", "ln", "install", "rsync", "ditto", "link"):
        _copy(ctx, cmd, args, cwd)
        return
    if cmd in ("sed", "gsed", "perl"):
        paths = sed_perl_inplace_files(cmd, args)
    elif cmd == "dd":
        paths = dd_outputs(args)
    elif cmd in ("tee", "touch", "truncate", *_DELETIONS):
        paths = copy_operands(cmd, args)
    else:
        return
    for path in paths:
        refuse_global_gitconfig(ctx, path, cwd, cmd, deleting=cmd in _DELETIONS)
