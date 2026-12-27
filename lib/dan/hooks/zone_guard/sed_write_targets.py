import fnmatch
import os
import re
from pathlib import Path

from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.mentioned_docs import mentioned_docs
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.sed_script_targets import sed_script_targets
from dan.model.errors import TextError


def _is_stream(word):
    return word in ("-", "/dev/stdin") or word.startswith(("/dev/fd/", "/proc/self/fd/"))


def _repeated_script(command, word):
    name = Path(word).name
    if not name or _is_stream(word):
        return False
    command = command.translate(str.maketrans("", "", "'\"\\"))
    if len(re.findall(rf"{re.escape(name)}(?![\w.-])", command)) > 1:
        return True
    for token in re.split(r"[\s;&|<>()]+", command):
        pattern = re.sub(r"\{[^{}]*\}", "*", token)
        if re.search(r"[*?\[]", pattern) and fnmatch.fnmatchcase(name, Path(pattern).name):
            return True
    return False


def _read_script(ctx, word, cwd):
    if _is_stream(word) or (cwd is None and not os.path.isabs(ctx.expand(word))):
        return None
    path = resolve(ctx, word, cwd)
    if not ctx.isfile(path):
        return None
    try:
        return ctx.ports.files.read_text(path)
    except (OSError, TextError):
        return None


def _scripts(options):
    if scripts := [(key, value) for key, value in options if key in ("e", "f")]:
        return scripts, False
    operands = [value for key, value in options if key == "operand"]
    suffix = ("i", "") in options or ("I", "") in options
    scripts = [("e", value) for value in operands[:2 if suffix else 1]]
    return scripts, len(scripts) > 1


def _parse(ctx, kind, value, cwd, fallback_texts):
    if kind == "f":
        if _repeated_script(ctx.state.TOP_LEVEL_COMMAND, value):
            fallback_texts.append(ctx.state.TOP_LEVEL_COMMAND)
            return None, f"sed: the command writes the sed script it reads: `{value}`"
        text = _read_script(ctx, value, cwd)
        if text is None:
            fallback_texts.append(ctx.state.TOP_LEVEL_COMMAND)
            return None, f"sed: the guard cannot read script file `{value}`"
        fallback_texts.append(text)
    else:
        text = value
    parsed = sed_script_targets(text)
    if parsed is None:
        return None, f"sed: the guard cannot parse script `{value}`"
    return parsed, None


def _collect(ctx, options, cwd, fallback_texts):
    scripts, ambiguous = _scripts(options)
    targets = []
    failure = None
    file_failure = None
    parsed_any = False
    for kind, value in scripts:
        parsed, reason = _parse(ctx, kind, value, cwd, fallback_texts)
        if parsed is None:
            failure = failure or reason
            if kind == "f":
                file_failure = file_failure or reason
            continue
        parsed_any = True
        outputs, executes = parsed
        if executes and lane_session(ctx):
            return [], "sed: the script runs the pattern space as a shell command", file_failure
        targets.extend(outputs)
    return targets, None if ambiguous and parsed_any else failure, file_failure


def _script_refusal(ctx, options, process):
    files = [word for key, word in options if key == "f"]
    if not files or designer_seat(ctx):
        return None
    for word in files:
        if process or _is_stream(word):
            return (f"sed: the guard cannot read a sed script from stdin: `{word}`; "
                    "write the script to a file or pass it with -e")
    if ctx.state.AHEAD:
        return ("sed: another command runs ahead of sed -f on this line and could write its script; "
                "run sed -f on its own line")
    return None


def sed_write_targets(ctx, options: list[tuple[str, str]], args: list[str],
                      cwd: str | None, process: bool = False) -> tuple[list[str], str | None]:
    if reason := _script_refusal(ctx, options, process):
        return [], reason
    fallback_texts = []
    targets, failure, file_failure = _collect(ctx, options, cwd, fallback_texts)
    if lane_session(ctx):
        return targets, failure
    if file_failure and not designer_seat(ctx):
        return [], file_failure
    if failure or any(key == "unknown" for key, _ in options):
        targets.extend(mentioned_docs(" ".join(args + fallback_texts)))
    return targets, None
