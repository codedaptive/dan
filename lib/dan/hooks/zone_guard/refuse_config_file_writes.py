from pathlib import Path

from dan.hooks.zone_guard.copy_destination import copy_destination
from dan.hooks.zone_guard.copy_operands import copy_operands
from dan.hooks.zone_guard.dd_outputs import dd_outputs
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.zone_guard.resolve import resolve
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
                yield Path(path), known.endswith("/") or ctx.isdir(path)
        elif known and cwd is None:
            yield Path(known), True


def _source_folder(ctx, value, cwd):
    if not value or "\0" in value or (cwd is None and not Path(ctx.expand(value)).is_absolute()):
        return None
    source = Path(resolve(ctx, value, cwd))
    return source if ctx.isdir(source) else None


def _landings(ctx, cmd, sources, folder, cwd, into=True):
    for src in spread_words(ctx, sources, cwd):
        value = session_value(ctx, src, ctx.state.TOP_LEVEL_COMMAND)
        source = _source_folder(ctx, value, cwd)
        if source and (cmd == "ditto" or (cmd in ("cp", "rsync") and value.endswith(("/", "/.")))):
            refuse_global_gitconfig(ctx, str(folder), cwd, f"{cmd} into", contents_from=source)
        elif into or source:
            landing = folder / Path(value or src).name if into else folder
            refuse_global_gitconfig(ctx, str(landing), cwd, f"{cmd} into", tree=source is not None)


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
            refuse_global_gitconfig(ctx, src, cwd, "moving", tree=True)
    refuse_global_gitconfig(ctx, dest, cwd, f"{cmd} into")
    for folder, into in _folders(ctx, dest, cwd):
        _landings(ctx, cmd, words[:-1], folder, cwd, into)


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
