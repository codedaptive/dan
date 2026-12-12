from pathlib import Path

from zone_guard import state
from zone_guard.check_git import check_git
from zone_guard.check_git_apply import check_git_apply
from zone_guard.check_patch import check_patch
from zone_guard.check_staff_write import check_staff_write
from zone_guard.config import PKG_ROUTE
from zone_guard.copy_destination import copy_destination
from zone_guard.copy_operands import copy_operands
from zone_guard.deny import deny
from zone_guard.designer_seat import designer_seat
from zone_guard.docs_seat import docs_seat
from zone_guard.manifest_table import manifest_table
from zone_guard.resolve import resolve
from zone_guard.sed_perl_inplace_files import sed_perl_inplace_files
from zone_guard.session_value import session_value
from zone_guard.staff_refusal import staff_refusal
from zone_guard.workshop_word_paths import workshop_word_paths


def _targets(words, cwd):
    for word in words:
        yield from workshop_word_paths(word, cwd, git=False, destructive=True, line=state.TOP_LEVEL_COMMAND)


def _merges(cmd, sources):
    return cmd == "ditto" or (cmd == "rsync" and any(src.endswith(("/", "/.")) for src in sources))


def _check_copy(cmd, words, cwd):
    dest = copy_destination(cmd, words)
    if dest is None:
        return
    sources = words if cmd == "ln" and len(words) == 1 else words[:-1]
    if cmd == "mv":
        for src in sources:
            check_staff_write(src, cwd, cmd, destructive=True)
    check_staff_write(dest, cwd, f"{cmd} into", destructive=_merges(cmd, sources))
    for folder in _targets([dest], cwd):
        if Path(folder).is_dir():
            for src in sources:
                check_staff_write(str(Path(folder) / Path(src).name), cwd, f"{cmd} into")


def _judge_patch(path, cwd, how, literal=False, destructive=False):
    why = staff_refusal(resolve(path, cwd), destructive=destructive)
    if why:
        deny(f"{PKG_ROUTE}{how} {why}")


def _check_diff(cmd, args, cwd, stdin, process):
    if not designer_seat():
        reader = check_git_apply if cmd == "git" else check_patch
        expanded = [session_value(word, state.TOP_LEVEL_COMMAND) or word for word in args]
        reader(expanded, cwd, stdin, process, judge=_judge_patch,
               strict="workshop_files" in manifest_table() and not docs_seat())
    if cmd == "git":
        check_git(args, cwd, workshop_only=True)


def check_workshop_command(cmd: str, args: list[str], cwd: str | None, stdin: object = None,
                           process: bool = False) -> None:
    if cmd in ("patch", "git"):
        _check_diff(cmd, args, cwd, stdin, process)
        return
    if cmd in ("sed", "gsed", "perl"):
        for word in sed_perl_inplace_files(cmd, args):
            check_staff_write(word, cwd, f"{cmd} -i on")
        return
    words = copy_operands(cmd, args)
    if cmd in ("mv", "cp", "rsync", "install", "ln", "ditto", "link"):
        _check_copy(cmd, words, cwd)
    elif cmd in ("rm", "rmdir", "unlink", "tee", "touch", "truncate", "sudoedit"):
        for word in words:
            check_staff_write(word, cwd, cmd, destructive=cmd in ("rm", "rmdir", "unlink"))
