import os

from dan.hooks.words.brace_words import brace_words

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.expand_target import expand_target
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.glob_names_allow_list import glob_names_allow_list
from dan.hooks.zone_guard.literal_paths import literal_paths

_STREAMS = ("/dev/null", "/dev/stdout", "/dev/stderr")
_LIST = ("the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673); "
         "send the orchestrator a NOTE naming the path and the change")
_UNREAD = "write the path out, or make the change with the Edit tool"


def write_target(ctx, path, cwd, how):
    """The paths check_write judges for the write target `path`, read against cwd (`how` names the write in a
    refusal): each word its braces expand to (brace_words: the shell expands `{a,b}` and `{1..3}` before the command
    runs); then, for a word whose braces expand, the word read with its
    braces kept (literal_paths: the guard cannot tell a quoted `'{a,b}/f'` from an unquoted one). [] when there is
    nothing to judge: no path, an option word or a standard stream. The orchestrator's zone (ORC_ZONE: it edits the
    list) gets the expanded words as they are, a word still unknown (a `$VAR` it does not know) left out, then the
    literal reading's paths; it is refused a target holding a command substitution (`$(`, a backtick, or a word
    ending in the bare `$` an unquoted `$(` is split to), and a target holding a NUL byte raises ValueError, which
    decide refuses (unreadable_input). A lane is refused the whole target when
    its braces expand to too many words to judge, or when any one expanded word is refused (_lane_paths, which judges
    every word on its own); a pattern word gives the files it matches."""
    if not path or path.startswith("-") or path in _STREAMS:
        return []
    if ctx.ORC_ZONE:
        if "\0" in path:
            raise ValueError(f"{how} {path!r}: a path holding a NUL byte")
        if "$(" in path or "`" in path or path.endswith("$"):
            deny(f"{how} `{path}`: the guard cannot read a path a command substitution gives; {_UNREAD}")
        words = [known for word in brace_words(path) or [path] if (known := expand_target(ctx, word)) is not None]
        return words + literal_paths(ctx, path, cwd)
    words = brace_words(path)
    if words is None:
        deny(f"{PKG_ROUTE}{how} `{path}`: braces that expand to too many words to judge, any of which could be the "
             f"list; write each path out, or {_LIST}")
    return [p for word in words for p in _lane_paths(ctx, word, cwd, how)] + literal_paths(ctx, path, cwd)


def _lane_paths(ctx, word, cwd, how):
    """The paths a lane's brace-free write word `word` names, or a refusal, the first of: `$` or a backtick in a word
    whose last part is named as the list (guard-allow.toml, case-folded), whether or not it expands, since an
    expanded HOME may not be the one the shell sees (Orc #14963); a backtick, or a `$` still there after
    expand_target, since the guard runs no commands and tracks no assignments (`F=x; echo > $F` cannot be read, Orc
    #15471); a pattern that could name the list or a folder above it (glob_names_allow_list); a recursive (`**`)
    pattern past one of glob_matches' caps (more than GLOB_CAP files matched or FOLDER_CAP folders walked; the
    refusal names the one passed); a pattern that matches no file. Else the
    word, or each file its pattern matches (glob_matches), each judged by check_write as a write; a relative word
    with cwd unknown comes back as written, and check_write refuses it (Orc #15525)."""
    if ("$" in word or "`" in word) and os.path.basename(word.rstrip("/")).casefold() == "guard-allow.toml":
        deny(f"{PKG_ROUTE}{how} `{word}`: a path holding `$` or a backtick named as the team's allow list may be "
             f"the list; {_LIST}")
    known = expand_target(ctx, word)
    if known is None or "`" in known:
        deny(f"{PKG_ROUTE}{how} `{word}`: the guard cannot read this word (a variable it does not know, or a "
             f"command it would have to run); {_UNREAD}")
    if glob_names_allow_list(ctx, known, cwd):
        deny(f"{PKG_ROUTE}{how} `{word}`: a pattern that could name the team's allow list or a folder above it; "
             f"{_LIST}")
    matches = glob_matches(ctx, known, cwd)
    if isinstance(matches, str):
        deny(f"{PKG_ROUTE}{how} `{word}`: a recursive pattern that {matches}, past what the guard reads; "
             f"{_UNREAD}")
    if not matches:
        deny(f"{PKG_ROUTE}{how} `{word}`: a pattern that matches no file, so the guard cannot read what it writes; "
             f"{_UNREAD}")
    return matches
