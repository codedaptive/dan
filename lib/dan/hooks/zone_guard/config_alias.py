from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.line_home import line_home
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.unreadable_config import unreadable_config


def _same_folder(ctx, one, other):
    return bool(one) and ctx.ports.files.realpath(one) == ctx.ports.files.realpath(other)


def _configured(ctx, name, folder, args, envs, extra):
    session = ctx.env["HOME"]
    readings = [envs]
    if envs.get("HOME", line_home(ctx)) not in (None, session):
        readings.append({**envs, "HOME": session})
    for reading in readings:
        found = read_config(ctx, folder, args, reading, extra, ["--get", f"alias.{name}"])
        if found.returncode > 1 and ctx.ports.files.is_dir(folder):
            deny(GIT_ROUTE + f"git `{name}`: the guard cannot read the folder's git config (git config exited "
                 f"{found.returncode}); run the git commands the alias stands for by name")
        if found.returncode == 0:
            yield found.text().strip()


def _require_readable(ctx, name, folder, unknown):
    if unknown:
        reason = "the guard cannot read the alias"
        if lane_session(ctx):
            reason += (", and a lane may not move its zone ref (the guard's generated-write check reads "
                       "the request's base from it)")
        deny(GIT_ROUTE + f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)} set from `$`, a backtick or "
             f"`~`: {reason}; "
             "run the git commands the alias stands for by name")
    if not folder:
        deny(GIT_ROUTE + f"git `{name}` after a cd the guard cannot follow (a dir holding `$` or a backtick, or `-`): "
             "it cannot tell which folder's config the alias comes from; run it with git -C <folder> or from a "
             "literal folder")


def config_alias(ctx, name, folder, args, envs, extra):
    _require_readable(ctx, name, folder, unreadable_config(ctx, args, envs, extra))
    lines = ctx.state._SET_ON_LINE.get(name.lower(), {})
    if any(_same_folder(ctx, where, folder) for where in lines):
        here = {value for where, value in lines.items() if not where or _same_folder(ctx, where, folder)}
        if len(here) == 1:
            return here.pop()
    choices = set(lines.values())
    choices.update(_configured(ctx, name, folder, args, envs, extra))
    if len(choices) > 1:
        deny(GIT_ROUTE + f"git `{name}`: this line sets alias `{name}` in another folder, and `{folder}` may hold a "
             "different one; the guard cannot tell which one git runs; run the git commands the alias stands for by "
             "name")
    return choices.pop() if choices else None
