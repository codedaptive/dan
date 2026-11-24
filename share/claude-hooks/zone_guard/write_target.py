import os

from zone_guard.config import ORC_ZONE
from zone_guard.deny import deny
from zone_guard.expand_target import expand_target

_STREAMS = ("/dev/null", "/dev/stdout", "/dev/stderr")


def write_target(path, how):
    """The path check_write judges for the write target `path` (`how` names the write in a refusal), or None when
    there is nothing to judge: no path, an option word, a standard stream, or a path still unknown after
    expand_target. A lane (ORC_ZONE aside: the orchestrator edits the list) is refused a target holding `$` whose
    last part is named as the team's allow list (guard-allow.toml, case-folded), whether or not it expands: the guard
    tracks no assignments, so an expanded HOME may not be the one the shell sees (Orc #14963)."""
    if not path or path.startswith("-") or path in _STREAMS:
        return None
    if "$" in path and not ORC_ZONE and os.path.basename(path.rstrip("/")).casefold() == "guard-allow.toml":
        deny(f"{how} `{path}`: a path holding `$` named as the team's allow list (team/guard-allow.toml) may be the "
             "list, which is the orchestrator's to edit (Orc #14673)")
    return expand_target(path)
