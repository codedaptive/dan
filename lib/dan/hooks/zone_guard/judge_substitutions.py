from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.log import log
from dan.hooks.words.substitutions import substitutions
from dan.hooks.words.tokens import tokens

_BUDGET = 1024


def _by_pair(inners, pairs):
    grouped = {}
    for inner, choices in zip(inners, pairs):
        for pair in dict.fromkeys(choices):
            grouped.setdefault(pair, []).append(inner)
    return grouped.items()


def judge_substitutions(ctx, cmd, pairs, packages_only, envs, process=False):
    """Judges each substitution in `cmd` under its own distinct (folder, stdin) pairs, in first-seen pair order.
    A line whose substitutions cannot be read (substitutions raises ValueError, or RecursionError on nesting too deep
    for its reader) is refused; so is one with an inner command tokens() cannot read, outside packages_only. Under
    packages_only a line whose substitutions raise ValueError is skipped, unless it is itself the inner command of a
    substitution being judged; a RecursionError from the reader is refused in either mode, since it can hide a
    package manager at any depth. A ValueError or RecursionError raised while judging an inner command (a NUL in a
    path, nesting too deep for the checks) is refused in either mode; any that escapes the guard's checks is refused
    by decide() and mode_packages(). Once the top-level command's inner commands, by every path its checks take
    (nested substitutions, eval, bash -c, env -C and -S, sudo -s), would be judged more than _BUDGET times, the line
    is refused, in either mode."""
    check_command = ctx.check_command
    try:
        inners = substitutions(cmd)
        for inner in inners if not packages_only else ():
            tokens(inner)
    except (ValueError, RecursionError) as e:
        if packages_only and not ctx.state._judging and isinstance(e, ValueError):
            log(ctx, "substitution_unread", f"{e}: {cmd[:200]}".replace("\n", " "))
            return
        _refuse(ctx, cmd, e)
    ctx.state._judging += 1
    try:
        for (here, sin), bodies in _by_pair(inners, pairs):
            for inner in bodies:
                ctx.state.SUBSTITUTIONS_JUDGED += 1
                if ctx.state.SUBSTITUTIONS_JUDGED > _BUDGET:
                    deny(f"the guard cannot judge this many command substitutions ({_BUDGET}, counting each under "
                         "every folder its line runs in); run them on lines of their own")
                check_command(ctx, inner, here, packages_only, envs, sin, process)
    except (ValueError, RecursionError) as e:
        _refuse(ctx, cmd, e)
    finally:
        ctx.state._judging -= 1


def _refuse(ctx, cmd, e):
    log(ctx, "substitution_unread", f"{e}: {cmd[:200]}".replace("\n", " "))
    deny(f"the guard could not read a command substitution on this line ({e}); close it, or run its command on "
         "a line of its own")
