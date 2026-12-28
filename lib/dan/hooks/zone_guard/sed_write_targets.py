import fnmatch
import re
from collections import Counter
from pathlib import Path

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.command_words import command_words
from dan.hooks.words.glob_group import glob_group
from dan.hooks.words.left_words import left_words
from dan.hooks.words.substitutions import substitutions
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.mentioned_docs import mentioned_docs
from dan.hooks.zone_guard.sed_read_script import sed_read_script
from dan.hooks.zone_guard.sed_script_targets import sed_script_targets
from dan.hooks.zone_guard.sed_scripts import sed_scripts
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.stream_script_word import stream_script_word
from dan.hooks.zone_guard.writer_options import writer_options


def _line_words(command):
    if glob_group(command):
        raise ValueError("glob group")
    inners = substitutions(command)
    words = left_words(command) if inners else tokens(command)
    yield from words
    for inner in inners:
        yield from _line_words(inner)
    for segment in segments(words):
        _, rest, _, lines = command_words(segment)
        if rest and Path(rest[0]).name == "eval":
            lines = [*lines, " ".join(rest[1:]).removeprefix("-- ")]
        for line in lines:
            yield from _line_words(line)


def _expanded(words):
    for word in words:
        choices = brace_words(word)
        if choices is None:
            raise ValueError("too many brace expansions")
        yield from choices


def _write_words(command, options, args):
    words = _expanded(_line_words(command))
    operands = Counter(_expanded(word for key, word in options if key == "operand"))
    if any(key in ("i", "I", "in-place") for key, _ in options):
        yield from words
        yield from operands
        return
    yield from Counter(words) - (Counter(_expanded(args)) & operands)


def _repeated_script(command, word, options, args):
    name = Path(word).name
    if not name or stream_script_word(word):
        return False
    plain = command.translate(str.maketrans("", "", "'\"\\"))
    if len(re.findall(rf"{re.escape(name)}(?![\w.-])", plain, re.IGNORECASE)) > 1:
        return True
    try:
        return any(re.search(r"[*?\[]", pattern) and fnmatch.fnmatchcase(name.lower(), Path(pattern).name.lower())
                   for pattern in _write_words(command, options, args))
    except ValueError:
        return True


def _parse(ctx, options, args, index, cwd, fallback_texts):
    kind, value = options[index]
    if kind == "f":
        if _repeated_script(ctx.state.TOP_LEVEL_COMMAND, value, options, args):
            fallback_texts.append(ctx.state.TOP_LEVEL_COMMAND)
            return None, f"sed: the command writes the sed script it reads: `{value}`"
        text = sed_read_script(ctx, value, cwd)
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


def _collect(ctx, options, args, cwd, fallback_texts):
    scripts, ambiguous = sed_scripts(options)
    targets = []
    failure = None
    file_failure = None
    parsed_any = False
    for index in scripts:
        parsed, reason = _parse(ctx, options, args, index, cwd, fallback_texts)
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
               if key == "f" and not stream_script_word(word)]
    return bool(scripts) and all(word in ("<(", ">(") for word in scripts)


def _script_refusal(ctx, options, process):
    files = [word for key, word in options if key == "f"]
    for word in files:
        if (process or stream_script_word(word)) and not designer_seat(ctx):
            return (f"sed: the guard cannot read a sed script from stdin: `{word}`; "
                    "write the script to a file or pass it with -e")
    if not ctx.state.AHEAD or all(map(stream_script_word, files)):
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
    targets, failure, file_failure = _collect(ctx, options, args, cwd, fallback_texts)
    if lane_session(ctx):
        return targets, failure
    if file_failure and not designer_seat(ctx):
        return [], file_failure
    if failure or any(key == "unknown" for key, _ in options):
        targets.extend(mentioned_docs(" ".join(args + fallback_texts)))
    return targets, None
