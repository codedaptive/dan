from pathlib import Path

from dan.hooks.words.deny import deny
from dan.hooks.words.short_value import short_value
from dan.hooks.zone_guard.config_write_operands import config_write_operands
from dan.hooks.zone_guard.copy_destination import copy_destination
from dan.hooks.zone_guard.copy_operands import copy_operands
from dan.hooks.zone_guard.could_land_config import could_land_config
from dan.hooks.zone_guard.dd_outputs import dd_outputs
from dan.hooks.zone_guard.hard_link import hard_link
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.scp_operands import scp_operands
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
        else:
            yield None, True


def _source_folder(ctx, value, cwd):
    if not value or "\0" in value or (cwd is None and not Path(ctx.expand(value)).is_absolute()):
        return None
    source = Path(resolve(ctx, value, cwd))
    return source if ctx.isdir(source) else None


def _merges(cmd, value):
    return cmd == "ditto" or (cmd in ("cp", "rsync") and value.endswith(("/", "/.")))


def _remote_path(word):
    head = word.partition("/")[0]
    if ":" not in head:
        return None
    return word.partition("]:" if "]:" in head else ":")[2]


def _landing_source(ctx, cmd, src, cwd, recursive):
    value = session_value(ctx, src, ctx.state.TOP_LEVEL_COMMAND)
    name = value or src
    if cmd == "scp" and (remote := _remote_path(name)) is not None:
        return remote, None, recursive
    source = _source_folder(ctx, value, cwd)
    return name, source, source is not None


def _check_unplaced(ctx, cmd, src, name, source, tree):
    if (tree and source is None) or could_land_config(ctx, name, source):
        deny(f"{cmd} from `{src}`: the guard cannot rule out a global git config file; write the path out")


def _landings(ctx, cmd, sources, folder, cwd, into=True, recursive=False):
    for src in spread_words(ctx, sources, cwd):
        name, source, tree = _landing_source(ctx, cmd, src, cwd, recursive)
        if folder is None:
            _check_unplaced(ctx, cmd, src, name, source, tree)
        elif source and _merges(cmd, name):
            refuse_global_gitconfig(ctx, str(folder), cwd, f"{cmd} into", contents_from=source)
        elif into or tree:
            landing = folder / Path(name).name if into else folder
            refuse_global_gitconfig(ctx, str(landing), cwd, f"{cmd} into", tree=tree)


def _symbolic_copy(args):
    words = iter(args)
    for word in words:
        if word == "--":
            break
        letter, value = short_value(word, "Sts")
        if letter == "s" or word == "--symbolic-link":
            return True
        if word in ("--target-directory", "--suffix") or (letter and value is None):
            next(words, None)
    return False


def _check_sources(ctx, cmd, args, words, cwd):
    if cmd == "mv":
        for src in words[:-1]:
            refuse_global_gitconfig(ctx, src, cwd, "moving", tree=True)
    elif cmd == "link":
        refuse_global_gitconfig(ctx, words[0], cwd, cmd)
    elif cmd == "ln" or hard_link(cmd, args) or (cmd == "cp" and _symbolic_copy(args)):
        for src in words[:-1] or words:
            refuse_global_gitconfig(ctx, src, cwd, f"{cmd} from")


def _copy_words(cmd, args):
    if cmd != "scp":
        return copy_operands(cmd, args), False
    words, recursive = scp_operands(args)
    if words and _remote_path(words[-1]) is not None:
        return [], False
    return words, recursive


def _copy(ctx, cmd, args, cwd):
    for option, path in split_rsync_writes(cmd, args)[0]:
        refuse_global_gitconfig(ctx, path, cwd, f"{cmd} {option}")
    words, recursive = _copy_words(cmd, args)
    dest = copy_destination(cmd, words)
    if dest is None or "\0" in dest:
        return
    _check_sources(ctx, cmd, args, words, cwd)
    if len(words) == 1 and cmd in ("ln", "rsync"):
        if cmd == "ln":
            _landings(ctx, cmd, words, Path("."), cwd)
        return
    refuse_global_gitconfig(ctx, dest, cwd, f"{cmd} into")
    for folder, into in _folders(ctx, dest, cwd):
        _landings(ctx, cmd, words[:-1], folder, cwd, into, recursive)


def refuse_config_file_writes(ctx, cmd: str, args: list[str], cwd: str | None) -> None:
    if cmd in ("cp", "mv", "ln", "install", "rsync", "ditto", "link", "scp"):
        _copy(ctx, cmd, args, cwd)
        return
    if cmd in ("sed", "gsed", "perl"):
        paths = sed_perl_inplace_files(cmd, args)
    elif cmd == "dd":
        paths = dd_outputs(args)
    elif cmd in ("tee", "sponge", "sudoedit", *_DELETIONS):
        paths = copy_operands(cmd, args)
    else:
        for write in config_write_operands(ctx, cmd, args, cwd):
            refuse_global_gitconfig(ctx, write.path, cwd, cmd, deleting=write.deleting,
                                    tree=write.tree, suffix=write.suffix)
        return
    for path in paths:
        refuse_global_gitconfig(ctx, path, cwd, cmd, deleting=cmd in _DELETIONS)
