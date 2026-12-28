import re

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.zone_guard.refuse_git_include import refuse_git_include
from dan.hooks.zone_guard.unread_value import unread_value
from dan.hooks.zone_guard.unreadable_config import unreadable_config
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS


def _refuse_unreadable_key(ctx, name, given, envs):
    unknown = [setting for setting in unreadable_config(ctx, [], envs, [])
               if re.fullmatch(r"GIT_CONFIG_(COUNT|PARAMETERS|KEY_[0-9]+)", setting)]
    for word, spec, option in command_config(given):
        key = spec.partition("=")[0] if word == "-c" else spec.rpartition("=")[0]
        if unread_value(key):
            unknown.append(spec if word == "-c" else option)
    if unknown:
        deny(f"{PKG_ROUTE}git `{name}` with {', '.join(f'`{u}`' for u in unknown)}: "
             "the guard cannot read the key, which may be a config include; run git without it")


def refuse_include_gate(ctx, args: list[str], cwd: str | None, envs: dict[str, str],
                        options: tuple[list[str | None], int, list[str], list[str]]) -> None:
    folders, i, _, _ = options
    if i < len(args) and args[i] in GIT_BUILTINS:
        _refuse_unreadable_key(ctx, args[i], args[:i], envs)
    for folder in folders:
        def lookup(name: str, extra: list[str], base=folder or cwd or ctx.SWT) -> str | None:
            if name in GIT_BUILTINS:
                if extra:
                    _refuse_unreadable_key(ctx, name, args[:i] + extra, envs)
                return None
            return config_alias(ctx, name, base, args, envs, extra)

        refuse_git_include(args, i, envs, lookup)
