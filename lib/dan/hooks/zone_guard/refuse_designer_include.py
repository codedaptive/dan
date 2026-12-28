from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.refuse_git_include import refuse_git_include
from dan.hooks.zone_guard.unread_value import unread_value


def refuse_designer_include(ctx, args: list[str], i: int, envs: dict[str, str]) -> None:
    if not designer_seat(ctx):
        return
    refuse_git_include(args, i, envs, pointers=False)
    for word, spec, option in command_config(args[:i]):
        key = spec.partition("=")[0] if word == "-c" else spec.rpartition("=")[0]
        if unread_value(key) or any(char in key for char in "*?[{"):
            command = f"git `{args[i]}`" if i < len(args) else "git"
            deny(f"{PKG_ROUTE}{command} with `{option}`: the shell makes its key, so it may be include.path "
                 "and pull in config that defines a `!` alias the guard cannot read; write the key out")
