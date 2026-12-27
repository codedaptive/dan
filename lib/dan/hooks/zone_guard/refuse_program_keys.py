from dan.hooks.session import Session
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.alias_expansion import alias_expansion
from dan.hooks.zone_guard.config_option_words import config_option_words
from dan.hooks.zone_guard.config_sources import config_sources
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.line_alias import line_alias
from dan.hooks.zone_guard.line_settings import line_settings
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.program_key_seat import program_key_seat
from dan.hooks.zone_guard.refuse_program_settings import refuse_program_settings
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS

_WHY = "which this seat may not set on a git line; run git without it"


def refuse_program_keys(ctx: Session, args: list[str], expanded: list[str], folder: str,
                        envs: dict[str, str]) -> None:
    if not program_key_seat(ctx):
        return
    i = git_options(["git", *args])[1] - 1
    given, extra = args[:i], []
    command = f"git `{args[i]}`" if i < len(args) else "git"
    refuse_program_settings(line_settings(given, envs), command, _WHY)
    aliases, _ = option_aliases(given, envs)
    sources = config_sources(given, envs)

    def resolve(words, options, lookup):
        refuse_program_settings(line_settings(options, envs, argv_only=True), command, _WHY)
        extra.extend(config_option_words(options))
        if words[0] in GIT_BUILTINS:
            return None
        return alias_expansion(ctx, words[0], lookup, folder, expanded, envs, extra, sources, given)

    for words in alias_chain(args[i:], aliases, envs, includes=sources, resolve=resolve):
        pass
    if not lane_session(ctx):
        line_alias(ctx, words, given, envs, folder)
