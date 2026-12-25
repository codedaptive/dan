import os

from dan.hooks.zone_guard.orc_package_refusal import orc_package_refusal
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.crew_zone_folder import crew_zone_folder
from dan.hooks.zone_guard.crew_zone_refusal import crew_zone_refusal
from dan.hooks.zone_guard.generated_write import generated_write
from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.guard_allow import guard_allowed
from dan.hooks.zone_guard.is_allow_file import is_allow_file
from dan.hooks.zone_guard.lane_refusal import lane_refusal
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.refuses_write import refuses_write
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.hooks.zone_guard.write_target import write_target


def check_write(ctx, path, cwd, how, literal=False, destructive=False):
    if literal:
        for p in dict.fromkeys((path, glued_tilde(path))) if path else ():
            _check_one(ctx, p, cwd, how, destructive)
        return
    for p in write_target(ctx, path, cwd, how):
        _check_one(ctx, p, cwd, how, destructive)
    if quoted_tilde(ctx, path):
        for p in write_target(ctx, glued_tilde(path), cwd, how):
            _check_one(ctx, p, cwd, how, destructive)


def _check_one(ctx, path, cwd, how, destructive):
    """check_write's rules for one known path, whose braces, if any, are literal characters."""
    if cwd is None and not os.path.isabs(ctx.expand(path)):
        if ctx.ORC_ZONE:
            if "\0" in path:
                raise ValueError(f"{how} {path!r}: a path holding a NUL byte")
            return
        deny(f"{how} `{path}`: a relative path in a folder the guard cannot know (after a cd it cannot read, or under "
             f"sudo -i or sudo -R); write the path out, or make the change with the Edit tool")
    p = resolve(ctx, path, cwd)
    why = staff_refusal(ctx, p, destructive)
    if why:
        deny(f"{PKG_ROUTE}{how} {why}")
    if ctx.ORC_ZONE:
        why = orc_package_refusal(ctx, p, ctx.manifest, str(ctx.CT_HOME))
        if why:
            deny(f"{how} `{p}`: {why}")
    elif is_allow_file(ctx, p):
        deny(f"{how} `{p}`: the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673)")
    elif crew_zone_folder(ctx, p):
        deny(crew_zone_refusal(ctx, f"{how} `{p}`", cwd))
    elif refuses_write(ctx, p) and not generated_write(ctx, p) and not guard_allowed(ctx, p, "write"):
        deny(lane_refusal(ctx, f"{how} `{p}`", p), ask=(p, "write"))
