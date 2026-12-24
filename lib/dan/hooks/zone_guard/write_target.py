import os

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.brace_targets import brace_targets
from dan.hooks.zone_guard.expand_target import expand_target
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.glob_names_allow_list import glob_names_allow_list
from dan.hooks.zone_guard.literal_paths import literal_paths

_STREAMS = ("/dev/null", "/dev/stdout", "/dev/stderr")
_LIST = "the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673)"
_UNREAD = "write the path out, or make the change with the Edit tool"


def write_target(ctx, path, cwd, how):
    """The paths check_write judges for the write target `path`, read against cwd (`how` names the write in a
    refusal): each word its braces expand to (brace_words: the shell expands `{a,b}` and `{1..3}` before the command
    runs), HOME and CODETEAM_* expanded (expand_target); then, for a word whose braces expand, the word read with its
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
        return _orc_paths(ctx, path, how) + literal_paths(ctx, path, cwd)
    targets = brace_targets(ctx, path)
    if targets is None:
        deny(f"{how} `{path}`: braces that expand to too many words to judge, any of which could be the list; {_LIST}")
    return [p for word, known in targets for p in _lane_paths(ctx, word, known, cwd, how)] + literal_paths(ctx, path, cwd)


def _orc_paths(ctx, path, how):
    if "\0" in path:
        raise ValueError(f"{how} {path!r}: a path holding a NUL byte")
    if "$(" in path or "`" in path or path.endswith("$"):
        deny(f"{how} `{path}`: the guard cannot read a path a command substitution gives; {_UNREAD}")
    return [known for _, known in brace_targets(ctx, path) or [(path, expand_target(ctx, path))] if known is not None]


def _lane_paths(ctx, word, known, cwd, how):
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
        deny(f"{how} `{word}`: a path holding `$` or a backtick named as the team's allow list may be the list; {_LIST}")
    if known is None or "`" in known:
        deny(f"{how} `{word}`: the guard cannot read this word (a variable it does not know, or a command it would "
             f"have to run); {_UNREAD}")
    if glob_names_allow_list(ctx, known, cwd):
        deny(f"{how} `{word}`: a pattern that could name the team's allow list or a folder above it; {_LIST}")
    matches = glob_matches(ctx, known, cwd)
    if isinstance(matches, str):
        deny(f"{how} `{word}`: a recursive pattern that {matches}, past what the guard reads; {_UNREAD}")
    if not matches:
        deny(f"{how} `{word}`: a pattern that matches no file, so the guard cannot read what it writes; {_UNREAD}")
    return matches
