import shlex

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.environment_config import environment_config
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.unread_value import unread_value
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS

_KEY = "core.sshcommand"


def _option_commands(options, envs):
    for word, spec, option in command_config(options):
        if word == "-c":
            key, _, value = spec.partition("=")
            source = None
        else:
            key, _, variable = spec.rpartition("=")
            value, source = envs.get(variable), option
        if key.lower() == _KEY:
            yield value, source


def _environment_commands(envs):
    for key, value, source in environment_config(envs):
        if key.lower() == _KEY:
            yield value, source
    if "GIT_SSH_COMMAND" in envs:
        yield envs["GIT_SSH_COMMAND"], "GIT_SSH_COMMAND"
    if "GIT_SSH" in envs:
        yield shlex.quote(envs["GIT_SSH"]), "GIT_SSH"


def _clone_options(words):
    options = []
    for word in words[:words.index("--")] if "--" in words else words:
        name, glued, value = word.partition("=")
        if len(name) > 2 and "--config".startswith(name):
            options += ["-c", value] if glued else ["-c"]
        else:
            options.append(word)
    return options


def refuse_ssh_command(ctx, args: list[str], cwd: str | None, envs: dict[str, str], *, packages_only: bool) -> None:
    """Judges each ssh command the line hands git (its words `args` after `git`, a clone's own config options, the
    aliases set on the line, and the variables `envs`) as a command line git runs, under the seat's own rules
    (packages_only as check_command takes it). A variable's value the guard cannot read is refused."""
    def judge(commands):
        for value, source in commands:
            if source and unread_value(value):
                deny(f"{PKG_ROUTE}git with `{source}`: the guard cannot read the ssh command git would run; "
                     "set core.sshCommand with -c or run git without it")
            ctx.check_command(ctx, value, cwd, packages_only)

    def resolve(words, options, known):
        judge(_option_commands(options, envs))
        return None if words[0] in GIT_BUILTINS else known.get(words[0].lower())

    i = git_options(["git", *args])[1] - 1
    given = args[:i]
    judge(_option_commands(given, envs))
    judge(_environment_commands(envs))
    for words in alias_chain(args[i:], option_aliases(given, envs)[0], envs, resolve=resolve):
        if words[:1] == ["clone"]:
            judge(_option_commands(_clone_options(words[1:]), envs))
