from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.unreadable_config import unreadable_config


def config_alias(ctx, name, folder, args, envs, extra):
    """alias.NAME as the git command `args` reads it (read_config: `git -C <folder> <its global options> <extra>
    config --get alias.NAME`, with `envs`, the command's VAR=value prefix as check_git was given it); None when it is
    not set. `extra` are the -c and --config-env options the alias expansions before this lookup carried, which git
    applies to it too. Refused, since the alias is then one the guard cannot read: a config unreadable_config names
    (a prefix config variable holding `$`, a backtick or `~`, a global option or `extra` word holding `$` or a
    backtick, a folder starting with `~`)."""
    unknown = unreadable_config(args, envs, extra)
    if unknown:
        deny(GIT_ROUTE + f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)} set from `$`, a backtick or "
             "`~`: the guard cannot read the alias, and a lane may not move its zone ref (the guard's "
             "generated-write check reads the request's base from it); "
             "run the git commands the alias stands for by name")
    found = read_config(ctx, folder, args, envs, extra, ["--get", f"alias.{name}"])
    return found.text().strip() if found.returncode == 0 else None
