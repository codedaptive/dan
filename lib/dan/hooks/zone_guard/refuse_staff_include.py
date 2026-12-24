from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS, config_includes, option_aliases
from dan.hooks.zone_guard.refuse_config_write import refuse_config_write
from dan.hooks.zone_guard.spec_guard_seat import spec_guard_seat
from dan.model.errors import Denied


def _redirected(args, i, envs):
    if i < len(args):
        try:
            refuse_config_write(args[i], args[i + 1:], envs)
        except Denied as error:
            return str(error)
    return "the guard cannot read redirected git config"


def refuse_staff_include(ctx, args: list[str], i: int, envs: dict[str, str]) -> None:
    if not (docs_seat(ctx) or spec_guard_seat(ctx)):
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
         "included config can define a `!` alias the guard cannot read")
