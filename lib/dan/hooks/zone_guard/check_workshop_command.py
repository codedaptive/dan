import os
from pathlib import Path

from dan.hooks.words.brace_words import brace_words
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_interpreter_writes import check_interpreter_writes
from dan.hooks.zone_guard.check_staff_diff import check_staff_diff
from dan.hooks.zone_guard.check_staff_write import check_staff_write
from dan.hooks.zone_guard.copy_destination import copy_destination
from dan.hooks.zone_guard.copy_operands import copy_operands
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.glued_operand import glued_operand
from dan.hooks.zone_guard.inner_git import inner_git
from dan.hooks.zone_guard.refuse_named_doc import refuse_named_doc
from dan.hooks.zone_guard.refuse_global_gitconfig import refuse_global_gitconfig
from dan.hooks.zone_guard.refuse_unplaced_interface import refuse_unplaced_interface
from dan.hooks.zone_guard.sed_perl_inplace_files import sed_perl_inplace_files
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.split_rsync_writes import split_rsync_writes
from dan.hooks.zone_guard.spread_words import spread_words
from dan.hooks.zone_guard.staff_write_paths import staff_write_paths
from dan.hooks.zone_guard.word_readings import word_readings


def _merges(cmd, sources):
    return cmd == "ditto" or (cmd == "rsync" and any(src.endswith(("/", "/.")) for src in sources))


def _check_rsync_writes(ctx, cmd, args, cwd):
    for option, path in split_rsync_writes(cmd, args)[0]:
        check_staff_write(ctx, path, cwd, f"{cmd} {option} into", destructive=option.startswith("--backup-dir="))


def _check_copy(ctx, cmd, args, cwd):
    _judge_copy(ctx, cmd, copy_operands(cmd, args), cwd)
    glued = [glued_operand(ctx, a) if a.startswith("-") else a for a in args]
    if glued != args:
        _judge_copy(ctx, cmd, copy_operands(cmd, glued), cwd)


def _judge_copy(ctx, cmd, words, cwd):
    dest = copy_destination(cmd, words)
    if dest is None:
        return
    sources = words if cmd == "ln" and len(words) == 1 else words[:-1]
    if cmd == "mv":
        for src in sources:
            check_staff_write(ctx, src, cwd, cmd, destructive=True)
    check_staff_write(ctx, dest, cwd, f"{cmd} into", destructive=_merges(cmd, sources))
    _judge_landings(ctx, cmd, sources, dest, cwd)


def _unexpanded(src, cwd):
    relative = cwd is None and not os.path.isabs(os.path.expanduser(src))
    return brace_words(src) is None or (relative and not GLOB_CHARS.isdisjoint(Path(src).name))


def _judge_landings(ctx, cmd, sources, dest, cwd):
    spread = [src.rstrip("/") or src for src in spread_words(ctx, sources, cwd)]
    readings = word_readings(ctx, dest, cwd, git=False, line=ctx.state.TOP_LEVEL_COMMAND)
    if any(not isinstance(result, list) for _, _, result in readings):
        for src in spread:
            refuse_unplaced_interface(ctx, src, may_name=_unexpanded(src, cwd))
    for folder in staff_write_paths(ctx, dest, cwd):
        if ctx.isdir(Path(folder)):
            for src in spread:
                check_staff_write(ctx, str(Path(folder) / Path(src).name), cwd, f"{cmd} into")


def check_workshop_command(ctx, cmd: str, args: list[str], cwd: str | None, stdin: object = None,
                           process: bool = False, envs: dict | None = None) -> None:
    if cmd == "git":
        check_git(ctx, args, cwd, envs, workshop_only=True, stdin=stdin, process=process)
        return
    if cmd == "patch":
        expanded = [session_value(ctx, word, ctx.state.TOP_LEVEL_COMMAND) or word for word in args]
        check_staff_diff(ctx, cmd, expanded, cwd, stdin, process, envs)
        return
    words = [cmd, *args]
    if cmd in ("sed", "gsed", "perl"):
        for word in sed_perl_inplace_files(cmd, args):
            check_staff_write(ctx, word, cwd, f"{cmd} -i on")
        refuse_named_doc(ctx, cmd, args, cwd, stdin, process)
        check_interpreter_writes(ctx, cmd, words, cwd, check_staff_write, True, envs or {}, stdin, process)
        return
    if cmd in ("mv", "cp", "rsync", "install", "ln", "ditto", "link"):
        _check_rsync_writes(ctx, cmd, args, cwd)
        _check_copy(ctx, cmd, args, cwd)
    elif cmd in ("rm", "rmdir", "unlink", "tee", "touch", "truncate", "sudoedit"):
        for word in copy_operands(cmd, args):
            if cmd == "tee":
                refuse_global_gitconfig(ctx, word, cwd, "writing")
            check_staff_write(ctx, word, cwd, cmd, destructive=cmd in ("rm", "rmdir", "unlink"))
    else:
        refuse_named_doc(ctx, cmd, args, cwd, stdin, process)
        check_interpreter_writes(ctx, cmd, words, cwd, check_staff_write, True, envs or {}, stdin, process)
        inner_git(ctx, cmd, words, cwd, envs or {}, workshop_only=True, stdin=stdin)
