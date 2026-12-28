from collections.abc import Callable

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS, option_aliases
from dan.hooks.zone_guard.refuse_config_write import refuse_config_write
from dan.hooks.zone_guard.refuse_include import refuse_include
from dan.model.errors import Denied


def _redirected(args, i, envs):
    if i < len(args):
        try:
            refuse_config_write(args[i], args[i + 1:], envs)
        except Denied as error:
            return str(error)
    return "the guard cannot read redirected git config; run git without redirected config"


def refuse_git_include(args: list[str], i: int, envs: dict[str, str],
                       lookup: Callable[[str, list[str]], str | None] | None = None, *,
                       pointers: bool = True) -> None:
    command = f"git `{args[i]}`" if i < len(args) else "git"
    if pointers:
        for variable in CONFIG_POINTERS:
            if variable in envs:
                deny(f"{PKG_ROUTE}{command} with `{variable}`: {_redirected(args, i, envs)}")
    includes = config_includes(args[:i], envs)
    if includes:
        refuse_include(command, includes)
    if i >= len(args):
        return
    aliases, _ = option_aliases(args[:i], envs)
    for expansion in alias_chain(args[i:], aliases, envs, lookup, includes=includes):
        if includes:
            refuse_include(command, includes)
        if expansion[0].startswith("!"):
            return
