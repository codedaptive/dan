from dan.hooks.session import Session
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.is_program_key import is_program_key
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.walls import walls
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS


def _refuse(options, command):
    for word, spec, option in command_config(options):
        key = spec.partition("=")[0] if word == "-c" else spec.rpartition("=")[0]
        if is_program_key(key):
            deny(f"{GIT_ROUTE}{command} with `{option}`: the key makes git run a program, which this seat may not "
                 "set on a git line; run git without it")


def refuse_program_keys(ctx: Session, args: list[str], envs: dict[str, str]) -> None:
    if not (read_only_seat(ctx) or active(ctx) or walls(ctx)):
        return
    i = git_options(["git", *args])[1] - 1
    command = f"git `{args[i]}`" if i < len(args) else "git"
    _refuse(args[:i], command)
    aliases, _ = option_aliases(args[:i], envs)

    def resolve(words, options, lookup):
        _refuse(options, command)
        return None if words[0] in GIT_BUILTINS else lookup.get(words[0].lower())

    for _ in alias_chain(args[i:], aliases, envs, resolve=resolve):
        pass
