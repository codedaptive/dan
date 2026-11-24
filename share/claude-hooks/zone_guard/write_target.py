import os

from brace_words import brace_words
from zone_guard.config import ORC_ZONE
from zone_guard.deny import deny
from zone_guard.expand_target import expand_target
from zone_guard.glob_names_allow_list import glob_names_allow_list
from zone_guard.is_allow_file import is_allow_file
from zone_guard.resolve import resolve

_STREAMS = ("/dev/null", "/dev/stdout", "/dev/stderr")
_LIST = "the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673)"


def write_target(path, cwd, how):
    """The path check_write judges for the write target `path`, read against cwd (`how` names the write in a
    refusal), or None when there is nothing to judge: no path, an option word, a standard stream, or a path still
    unknown after expand_target. For a lane (ORC_ZONE aside: the orchestrator edits the list) the target is first
    read as each word its braces expand to (brace_words: the shell expands `{a,b}` and `{1..3}` before the command
    runs), and refused when they are too many to judge or any of them breaks a list rule: it is the list
    (is_allow_file, for a word its braces made: check_write judges a path without braces); it holds `$` or a backtick and its last part is named as the list (guard-allow.toml,
    case-folded), whether or not it expands, since the guard tracks no assignments and runs no commands, so an
    expanded HOME may not be the one the shell sees (Orc #14963); it is a pattern which could name the list or a
    folder above it (glob_names_allow_list), which the shell expands before the command runs; or it holds an odd
    number of backticks: tokens() splits a command substitution at its spaces, so the word is part of one and the
    name it gives cannot be read. Any other word holding a backtick and no `$` is judged as written. The target
    returned keeps its braces: check_write expands them again for its other rules."""
    if not path or path.startswith("-") or path in _STREAMS:
        return None
    if ORC_ZONE:
        return expand_target(path)
    words = brace_words(path)
    if words is None:
        deny(f"{how} `{path}`: braces that expand to too many words to judge, any of which could be the list; {_LIST}")
    for word in words:
        known = _judged(word, cwd, how)
        if word != path and known is not None and _is_list(known, cwd):
            deny(f"{how} `{path}`: its braces expand to `{word}`, the allow list; {_LIST}")
    return expand_target(path)


def _is_list(known, cwd):
    """Whether the expanded word `known`, read against cwd, is the allow list; False for a relative word with cwd
    unknown."""
    return (cwd is not None or os.path.isabs(os.path.expanduser(known))) and is_allow_file(resolve(known, cwd))


def _judged(word, cwd, how):
    """`word` as expand_target reads it, once write_target's `$`, backtick and pattern rules have not refused it."""
    if ("$" in word or "`" in word) and os.path.basename(word.rstrip("/")).casefold() == "guard-allow.toml":
        deny(f"{how} `{word}`: a path holding `$` or a backtick named as the team's allow list may be the list; {_LIST}")
    if word.count("`") % 2:
        deny(f"{how} `{word}`: part of a command substitution the guard cannot read; write to a path written out")
    known = expand_target(word)
    if known is not None and glob_names_allow_list(known, cwd):
        deny(f"{how} `{word}`: a pattern that could name the team's allow list or a folder above it; {_LIST}")
    return known
