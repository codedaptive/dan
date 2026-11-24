import os

from zone_guard.config import ORC_ZONE
from zone_guard.deny import deny
from zone_guard.expand_target import expand_target
from zone_guard.glob_names_allow_list import glob_names_allow_list

_STREAMS = ("/dev/null", "/dev/stdout", "/dev/stderr")
_LIST = "the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673)"


def write_target(path, cwd, how):
    """The path check_write judges for the write target `path`, read against cwd (`how` names the write in a
    refusal), or None when there is nothing to judge: no path, an option word, a standard stream, or a path still
    unknown after expand_target. A lane (ORC_ZONE aside: the orchestrator edits the list) is refused a target holding
    `$` or a backtick whose last part is named as the team's allow list (guard-allow.toml, case-folded), whether or
    not it expands: the guard tracks no assignments and runs no commands, so an expanded HOME may not be the one the
    shell sees (Orc #14963). It is refused too a target that is a pattern which could name the list or a folder above
    it (glob_names_allow_list): the shell expands it before the command runs. A target holding an odd number of
    backticks is refused as well: tokens() splits a command substitution at its spaces, so the word is part of one and
    the name it gives cannot be read. Any other target holding a backtick and no `$` is judged as written."""
    if not path or path.startswith("-") or path in _STREAMS:
        return None
    if ORC_ZONE:
        return expand_target(path)
    if ("$" in path or "`" in path) and os.path.basename(path.rstrip("/")).casefold() == "guard-allow.toml":
        deny(f"{how} `{path}`: a path holding `$` or a backtick named as the team's allow list may be the list; {_LIST}")
    if path.count("`") % 2:
        deny(f"{how} `{path}`: part of a command substitution the guard cannot read; write to a path written out")
    known = expand_target(path)
    if known is not None and glob_names_allow_list(known, cwd):
        deny(f"{how} `{path}`: a pattern that could name the team's allow list or a folder above it; {_LIST}")
    return known
