from functools import partial
from pathlib import Path

from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.check_patch import check_patch
from dan.hooks.zone_guard.check_staff_write import check_staff_write
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.zone_guard.copy_destination import copy_destination
from dan.hooks.zone_guard.copy_operands import copy_operands
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.inner_git import inner_git
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.sed_perl_inplace_files import sed_perl_inplace_files
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.hooks.zone_guard.workshop_word_paths import workshop_word_paths
from dan.model.errors import Denied


def _targets(ctx, words, cwd):
    for word in words:
        yield from workshop_word_paths(ctx, word, cwd, git=False, destructive=True, line=ctx.state.TOP_LEVEL_COMMAND)


def _merges(cmd, sources):
    return cmd == "ditto" or (cmd == "rsync" and any(src.endswith(("/", "/.")) for src in sources))


def _check_copy(ctx, cmd, words, cwd):
    dest = copy_destination(cmd, words)
    if dest is None:
        return
    sources = words if cmd == "ln" and len(words) == 1 else words[:-1]
    if cmd == "mv":
        for src in sources:
            check_staff_write(ctx, src, cwd, cmd, destructive=True)
    check_staff_write(ctx, dest, cwd, f"{cmd} into", destructive=_merges(cmd, sources))
    for folder in _targets(ctx, [dest], cwd):
        if ctx.isdir(Path(folder)):
            for src in sources:
                check_staff_write(ctx, str(Path(folder) / Path(src).name), cwd, f"{cmd} into")


def _judge_patch(ctx, path, cwd, how, literal=False, destructive=False):
    why = staff_refusal(ctx, resolve(ctx, path, cwd), destructive=destructive)
    if why:
        deny(f"{PKG_ROUTE}{how} {why}")


def _check_diff(ctx, cmd, args, cwd, stdin, process, envs):
    if not designer_seat(ctx):
        reader = partial(check_git_apply, ctx, envs=envs) if cmd == "git" else partial(check_patch, ctx)
        expanded = [session_value(ctx, word, ctx.state.TOP_LEVEL_COMMAND) or word for word in args]
        strict = "workshop_files" in manifest_table(ctx) and not docs_seat(ctx)
        try:
            reader(expanded, cwd, stdin, process, judge=partial(_judge_patch, ctx), strict=strict)
        except Denied as error:
            if str(error).startswith(PKG_ROUTE):
                raise
            deny(f"{PKG_ROUTE}{error}")
    if cmd == "git":
        check_git(ctx, args, cwd, envs, workshop_only=True)


def check_workshop_command(ctx, cmd: str, args: list[str], cwd: str | None, stdin: object = None,
                           process: bool = False, envs: dict | None = None) -> None:
    if cmd in ("patch", "git"):
        _check_diff(ctx, cmd, args, cwd, stdin, process, envs)
        return
    if cmd in ("sed", "gsed", "perl"):
        for word in sed_perl_inplace_files(cmd, args):
            check_staff_write(ctx, word, cwd, f"{cmd} -i on")
        return
    words = copy_operands(cmd, args)
    if cmd in ("mv", "cp", "rsync", "install", "ln", "ditto", "link"):
        _check_copy(ctx, cmd, words, cwd)
    elif cmd in ("rm", "rmdir", "unlink", "tee", "touch", "truncate", "sudoedit"):
        for word in words:
            check_staff_write(ctx, word, cwd, cmd, destructive=cmd in ("rm", "rmdir", "unlink"))
    else:
        inner_git(ctx, cmd, [cmd, *args], cwd, envs or {}, workshop_only=True)
