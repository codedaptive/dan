import fnmatch
import os
import re
from collections import Counter
from pathlib import Path

from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.mentioned_docs import mentioned_docs
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.sed_script_targets import sed_script_targets
from dan.hooks.zone_guard.sed_scripts import sed_scripts
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.writer_options import writer_options
from dan.model.errors import TextError


def _is_stream(word):
    return word in ("-", "/dev/stdin") or word.startswith(("/dev/fd/", "/proc/self/fd/"))


def _write_words(command, options):
    words = tokens(command)
    operands = Counter(word for key, word in options if key == "operand")
    if any(key in ("i", "I", "in-place") for key, _ in options):
        yield from words
        yield from operands
        return
    own = next((rest for rest in (strip_prefix(split_redirects(seg)[0])[1] for seg in segments(words))
                if rest and os.path.basename(rest[0]) in ("sed", "gsed")), [])
    yield from Counter(words) - (Counter(own) & operands)


def _repeated_script(command, word, options):
    name = Path(word).name
    if not name or _is_stream(word):
        return False
    plain = command.translate(str.maketrans("", "", "'\"\\"))
    if len(re.findall(rf"{re.escape(name)}(?![\w.-])", plain)) > 1:
        return True
    for token in _write_words(command, options):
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


def _parse(ctx, options, index, cwd, fallback_texts):
    kind, value = options[index]
    if kind == "f":
        if _repeated_script(ctx.state.TOP_LEVEL_COMMAND, value, options):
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
    scripts, ambiguous = sed_scripts(options)
    targets = []
    failure = None
    file_failure = None
    parsed_any = False
    for index in scripts:
        parsed, reason = _parse(ctx, options, index, cwd, fallback_texts)
        if parsed is None:
            failure = failure or reason
            if options[index][0] == "f":
                file_failure = file_failure or reason
            continue
        parsed_any = True
        outputs, executes, _ = parsed
        if executes and lane_session(ctx):
            return [], "sed: the script runs the pattern space as a shell command", file_failure
        targets.extend(outputs)
    return targets, None if ambiguous and parsed_any else failure, file_failure


def _process_scripts(command):
    scripts = [word for segment in segments(tokens(command)) for key, word in writer_options("sed", segment)
               if key == "f" and not _is_stream(word)]
    return bool(scripts) and all(word in ("<(", ">(") for word in scripts)


def _script_refusal(ctx, options, process):
    files = [word for key, word in options if key == "f"]
    for word in files:
        if (process or _is_stream(word)) and not designer_seat(ctx):
            return (f"sed: the guard cannot read a sed script from stdin: `{word}`; "
                    "write the script to a file or pass it with -e")
    if not ctx.state.AHEAD or all(map(_is_stream, files)):
        return None
    if not process or not _process_scripts(ctx.state.TOP_LEVEL_COMMAND):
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
