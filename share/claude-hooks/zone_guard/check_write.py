import os

from orc_package_refusal import orc_package_refusal              # its writes: code package folders (D587)
from zone_guard.config import CT_HOME, ORC_ZONE
from zone_guard.deny import deny
from zone_guard.generated_write import generated_write
from zone_guard.guard_allow import guard_allowed
from zone_guard.is_allow_file import is_allow_file
from zone_guard.manifest import manifest
from zone_guard.refuses_write import refuses_write
from zone_guard.resolve import resolve


def check_write(path, cwd, how):
    """Refuse a write (the Write and Edit tools, or a shell write) to path, read against cwd. A lane (the orchestrator's zone, ORC_ZONE, aside) is refused the
    team's allow list file wherever a path the guard reads lies, a hard link in a free path or its own zone included
    (is_allow_file, Orc #14673); a path holding `$` is not read (the early return below). Otherwise a path refuses_write refuses, except a generated file its v5.5 request may carry
    (generated_write, SPEC v5.5 §18) and a path the team's allow list lists for its writes (guard_allow)."""
    if not path or path.startswith("-") or "$" in path or path in ("/dev/null", "/dev/stdout", "/dev/stderr"):
        return
    if cwd is None and not os.path.isabs(os.path.expanduser(path)):
        return   # after `cd $VAR` the folder is unknown
    p = resolve(path, cwd)
    if ORC_ZONE:   # D587: refused only in or on a code package folder, with the lane that should own it
        why = orc_package_refusal(p, manifest(), str(CT_HOME))
        if why:
            deny(f"{how} `{p}`: {why}")
    elif is_allow_file(p):
        deny(f"{how} `{p}`: the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673)")
    elif refuses_write(p) and not generated_write(p) and not guard_allowed(p, "write"):
        deny(f"{how} `{p}`", ask=(p, "write"))
