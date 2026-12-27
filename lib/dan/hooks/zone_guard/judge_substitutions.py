from dan.hooks.words.deny import deny
from dan.hooks.words.substitution_commands import substitution_commands
from dan.hooks.zone_guard.commands_ahead import commands_ahead
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.multiple_commands import multiple_commands
from dan.hooks.zone_guard.spend_judgement import spend_judgement
from dan.hooks.words.substitutions import substitutions
from dan.hooks.words.tokens import tokens

_BUDGET = 1024


def _by_pair(cmd, inners, pairs, packages_only):
    grouped = {}
    for index, (inner, choices) in enumerate(zip(inners, pairs)):
        commands = substitution_commands(cmd, inner, read=not packages_only)
        for pair in dict.fromkeys(choices):
            grouped.setdefault(pair, []).extend((index, command) for command in commands)
    return grouped.items()


def judge_substitutions(ctx, cmd, pairs, packages_only, envs, process=False):
    """Judges each substitution in `cmd` under its own distinct (folder, stdin) pairs, in first-seen pair order.
    A line whose substitutions cannot be read (substitutions raises ValueError, or RecursionError on nesting too deep
    for its reader) is refused; so is one with an inner command, or a here-doc body judged beside it
    (substitution_commands), that tokens() cannot read, outside packages_only. Under
    packages_only a line whose substitutions raise ValueError is skipped, unless it is itself the inner command of a
    substitution being judged; a RecursionError from the reader is refused in either mode, since it can hide a
    package manager at any depth. A ValueError or RecursionError raised while judging an inner command (a NUL in a
    path, nesting too deep for the checks) is refused in either mode; any that escapes the guard's checks is refused
    by decide() and mode_packages(). The top-level command shares _BUDGET across all substitution and glob qualifier
    bodies, including nested ones, counting each (folder, stdin) judgement. Exceeding it refuses the line in either
    mode."""
    try:
        inners = substitutions(cmd)
        if not inners:
            return
        for inner in inners if not packages_only else ():
            tokens(inner)
    except (ValueError, RecursionError) as e:
        if packages_only and not ctx.state._judging and isinstance(e, ValueError):
            log(ctx, "substitution_unread", f"{e}: {cmd[:200]}".replace("\n", " "))
            return
        _refuse(ctx, cmd, e)
    ctx.state._judging += 1
    try:
        with commands_ahead(ctx, multiple_commands(cmd)):
            _judge_pairs(ctx, _by_pair(cmd, inners, pairs, packages_only), packages_only, envs, process)
    except (ValueError, RecursionError) as e:
        _refuse(ctx, cmd, e)
    finally:
        ctx.state._judging -= 1


def _judge_pairs(ctx, pairs, packages_only, envs, process):
    for (here, sin), bodies in pairs:
        for index, inner in bodies:
            spend_judgement(ctx, _BUDGET)
            with commands_ahead(ctx, index > 0):
                ctx.check_command(ctx, inner, here, packages_only, envs, sin, process)


def _refuse(ctx, cmd, e):
    log(ctx, "substitution_unread", f"{e}: {cmd[:200]}".replace("\n", " "))
    deny(f"the guard could not read a command substitution on this line ({e}); close it, or run its command on "
         "a line of its own")
