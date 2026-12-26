from dan.hooks.session import Session
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.alias_expansion import alias_expansion
from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.config_option_words import config_option_words
from dan.hooks.zone_guard.config_sources import config_sources
from dan.hooks.zone_guard.environment_config import environment_config
from dan.hooks.zone_guard.is_program_key import is_program_key
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.line_alias import line_alias
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.walls import walls
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS


def _refuse_key(key, option, command):
    if is_program_key(key):
        deny(f"{GIT_ROUTE}{command} with `{option}`: the key makes git run a program, which this seat may not "
             "set on a git line; run git without it")


def _refuse(options, command):
    for word, spec, option in command_config(options):
        _refuse_key(spec.partition("=")[0] if word == "-c" else spec.rpartition("=")[0], option, command)


def refuse_program_keys(ctx: Session, args: list[str], expanded: list[str], folder: str,
                        envs: dict[str, str]) -> None:
    if not (read_only_seat(ctx) or active(ctx) or walls(ctx)):
        return
    i = git_options(["git", *args])[1] - 1
    given, extra = args[:i], []
    command = f"git `{args[i]}`" if i < len(args) else "git"
    _refuse(given, command)
    for key, _, source in environment_config(envs):
        _refuse_key(key, f"{source.replace('_VALUE_', '_KEY_')}={key}", command)
    aliases, _ = option_aliases(given, envs)
    sources = config_sources(given, envs)

    def resolve(words, options, lookup):
        _refuse(options, command)
        extra.extend(config_option_words(options))
        if words[0] in GIT_BUILTINS:
            return None
        return alias_expansion(ctx, words[0], lookup, folder, expanded, envs, extra, sources, given)

    for words in alias_chain(args[i:], aliases, envs, includes=sources, resolve=resolve):
        pass
    if not lane_session(ctx):
        line_alias(ctx, words, given, envs, folder)
