import os

from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_files_refusal import docs_files_refusal
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.first_operand import first_operand
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.mentioned_docs import PROTECTED_PREFIXES, mentioned_docs
from dan.hooks.zone_guard.names_protected_doc import names_protected_doc
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.program_text import program_text
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.sed_perl_inplace_files import sed_perl_inplace_files
from dan.hooks.zone_guard.shows_write import shows_write
from dan.hooks.zone_guard.sed_write_targets import sed_write_targets
from dan.hooks.zone_guard.stdin_file import PIPED, UNREAD
from dan.hooks.zone_guard.unknown_folder_refusal import unknown_folder_refusal
from dan.hooks.zone_guard.writer_options import writer_options

_SKIPPED = (NOT_RUNNERS - {"sort", "uniq"}) | set(
    "git patch tee rsync link sudoedit rg file ccting ccwuji codeteam-land".split())
_MAILERS = ("codeteam", "codeteam2", "ccdan")


def _outputs(ctx, cmd, args, cwd, process):
    options = list(writer_options(cmd, args))
    for key, value in options:
        if key == "unknown" and lane_session(ctx):
            return [], f"{cmd}: the guard cannot tell whether `{value}` takes a value"
    if cmd == "sort":
        return [value for key, value in options if key == "o"], None
    if cmd == "uniq":
        return [value for key, value in options if key == "operand"][1:2], None
    return sed_write_targets(ctx, options, args, cwd, process)


def _target_refusal(ctx, cmd, word, cwd, explicit):
    name = os.path.basename(word)
    if cwd is None and not os.path.isabs(ctx.expand(word)):
        if not names_protected_doc(name, PROTECTED_PREFIXES) or designer_seat(ctx) or docs_seat(ctx):
            return None
        return unknown_folder_refusal(cmd, word)
    path = resolve(ctx, word, cwd)
    if explicit or "." in name or ctx.isfile(path):
        return docs_files_refusal(ctx, path)
    return None


def _reads_only(cmd, args, text, fed):
    if cmd == "find":
        return not any(a.startswith(("-delete", "-exec", "-ok", "-fprint", "-fls")) for a in args)
    if cmd in ("awk", "gawk", "mawk", "nawk"):
        return not shows_write(cmd, text)
    if cmd == "perl":
        if sed_perl_inplace_files(cmd, args):
            return False
    elif cmd in ("python", "python3"):
        if args[:2] in (["-m", "py_compile"], ["-m", "compileall"]):
            return True
    elif cmd != "node":
        return False
    if program := program_text(cmd, [cmd, *args]):
        return not shows_write(cmd, program[1])
    return fed and not shows_write(cmd, text)


def _written_docs(ctx, cmd, args, stdin):
    text = " ".join(args)
    fed = stdin is UNREAD or stdin is PIPED
    if fed:
        text = f"{text} {ctx.state.TOP_LEVEL_COMMAND}"
    return [] if _reads_only(cmd, args, text, fed) else mentioned_docs(text)


def named_request_doc(ctx, cmd: str, args: list[str], cwd: str | None, stdin: object,
                      process: bool = False) -> str | None:
    """Judge sort, uniq and sed outputs and protected names in other writes. Reading a protected name is allowed."""
    if cmd in _SKIPPED or (cmd in _MAILERS and first_operand(args) == "say"):
        return None
    explicit = cmd in ("sed", "gsed", "sort", "uniq")
    if explicit:
        targets, reason = _outputs(ctx, cmd, args, cwd, process)
        if reason:
            return reason
    else:
        targets = _written_docs(ctx, cmd, args, stdin)
    for word in targets:
        if reason := _target_refusal(ctx, cmd, word, cwd, explicit):
            return reason
    return None
