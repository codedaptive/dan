import re
import shlex

from dan.hooks.words.config import GIT_ROUTE, PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.zone_guard.config_option_words import config_option_words
from dan.hooks.zone_guard.line_settings import line_settings
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.unread_parameters import unread_parameters
from dan.hooks.zone_guard.unread_value import unread_value
from dan.hooks.zone_guard.unreadable_config import unreadable_config
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS

_CLONE_CLUSTER = re.compile(r"-[^-bcjou]*c(.*)", re.DOTALL)
_NESTED_BODIES = 10


def _left_to_apply_alias(unknown):
    return bool(unknown) and all(word.startswith("--config-env=") for word in unknown)


def _ssh_settings(settings):
    return [(value, source) for key, value, source in settings if key.lower() == "core.sshcommand"]


def _ssh_variables(envs):
    for name, written in (("GIT_SSH_COMMAND", str), ("GIT_SSH", shlex.quote)):
        if name in envs:
            yield None if unread_value(envs[name]) else written(envs[name]), name


def _clone_options(words):
    options = []
    for word in words[:words.index("--")] if "--" in words else words:
        name, glued, value = word.partition("=")
        cluster = _CLONE_CLUSTER.fullmatch(word)
        if cluster:
            options += ["-c", cluster[1]] if cluster[1] else ["-c"]
        elif len(name) > 2 and "--config".startswith(name):
            options += ["-c", value] if glued else ["-c"]
        else:
            options.append(word)
    return options


def refuse_ssh_command(ctx, args: list[str], cwd: str | None, envs: dict[str, str], *,
                       packages_only: bool) -> list[tuple[str, dict[str, str]]]:
    """Judges each ssh command the line hands git (its words `args` after `git`, a clone's own config options, the
    aliases in force, and the variables `envs`) as a command line git runs, under the seat's own rules (packages_only
    as check_command takes it). An alias the line does not set is read from the git config of `cwd`, when that is
    known. A variable's value or a config the guard cannot read is refused, and so are `!` aliases nested more than
    _NESTED_BODIES deep. Returns the body of each `!` alias the line runs, followed by the call's own trailing words,
    not yet judged, with the aliases in force there."""
    if unread_parameters(envs):
        deny(f"{PKG_ROUTE}git with `GIT_CONFIG_PARAMETERS`: the guard cannot read the config git would apply; "
             "set it with -c or run git without it")
    bodies, extra = [], []

    def judge(commands):
        for value, source in commands:
            if value is None:
                deny(f"{PKG_ROUTE}git with `{source}`: the guard cannot read the ssh command git would run; "
                     "set core.sshCommand with -c or run git without it")
            ctx.check_command(ctx, value, cwd, packages_only)

    def judge_options(options):
        judge(_ssh_settings(line_settings(options, envs, argv_only=True)))

    def resolve(words, options, known):
        judge_options(options)
        extra.extend(config_option_words(options))
        name = words[0]
        if name in GIT_BUILTINS:
            return None
        expansion = known.get(name.lower())
        if expansion is None and cwd is not None and not _left_to_apply_alias(
                unreadable_config(placed, envs, extra)):
            expansion = config_alias(ctx, name, cwd, placed, envs, extra)
        if expansion and expansion.startswith("!"):
            if len(ctx.state.ALIAS_BODIES_JUDGED) >= _NESTED_BODIES:
                deny(f"{GIT_ROUTE}git `{name}`: its `!` aliases run each other more than {_NESTED_BODIES} deep, which "
                     "the guard cannot follow; run the git commands the alias stands for by name")
            body = " ".join([expansion[1:], shlex.join(words[1:])]) if words[1:] else expansion[1:]
            bodies.append((body, known.copy()))
        return expansion

    i = git_options(["git", *args])[1] - 1
    given = args[:i]
    placed = [word for k, word in enumerate(given) if "-C" not in given[max(k - 1, 0):k + 1]] + args[i:]
    judge(_ssh_settings(line_settings(given, envs)))
    judge(_ssh_variables(envs))
    aliases = ctx.state.GIT_LINE_ALIASES | option_aliases(given, envs)[0]
    for words in alias_chain(args[i:], aliases, envs, resolve=resolve):
        if words[:1] == ["clone"]:
            judge_options(_clone_options(words[1:]))
    return bodies
