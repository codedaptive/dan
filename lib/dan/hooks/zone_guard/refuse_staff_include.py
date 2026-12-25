from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS, option_aliases
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.refuse_config_write import refuse_config_write
from dan.model.errors import Denied


def _redirected(args, i, envs):
    if i < len(args):
        try:
            refuse_config_write(args[i], args[i + 1:], envs)
        except Denied as error:
            return str(error)
    return "the guard cannot read redirected git config; run git without redirected config"


def refuse_staff_include(ctx, args: list[str], i: int, envs: dict[str, str]) -> None:
    if not read_only_seat(ctx):
        return
    command = f"git `{args[i]}`" if i < len(args) else "git"
    for variable in CONFIG_POINTERS:
        if variable in envs:
            deny(f"{PKG_ROUTE}{command} with `{variable}`: {_redirected(args, i, envs)}")
    includes = config_includes(args[:i], envs)
    if includes:
        _refuse(command, includes)
    if i >= len(args):
        return
    aliases, _ = option_aliases(args[:i], envs)
    for expansion in alias_chain(args[i:], aliases, envs, includes=includes):
        if includes:
            _refuse(command, includes)
        if expansion[0].startswith("!"):
            return


def _refuse(command, includes):
    deny(f"{PKG_ROUTE}{command} with {', '.join(f'`{option}`' for option in includes)}: "
         "included config can define a `!` alias the guard cannot read; run git without the config include")
