from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.log import log
from dan.hooks.words.substitutions import substitutions
from dan.hooks.words.tokens import tokens

# How many substitutions' inner commands are being judged around the current call: a substitution under
# packages_only is skipped as unreadable (ValueError) only at the top, outside every inner command.
# How many inner commands one top-level command may judge, by whatever path its checks reach them (eval, bash -c,
# env -C and -S, sudo -s, nested substitutions): each inner is judged under every (folder, stdin) of its line, so
# nesting multiplies the work (`cd a; cd b; echo "$( ...nested... )"` grows about 3^depth) and a hook past Claude
# Code's timeout lets the call run. 1024 is above the deepest single chain the guard can judge (under 200 levels)
# and far below what a multiplying line would reach.
_BUDGET = 1024


def judge_substitutions(ctx, cmd, pairs, packages_only, envs, process=False):
    """Judges the inner command of each command substitution in `cmd` under each distinct (folder, stdin) of `pairs`.
    A line whose substitutions cannot be read (substitutions raises ValueError, or RecursionError on nesting too deep
    for its reader) is refused; so is one with an inner command tokens() cannot read, outside packages_only. Under
    packages_only a line whose substitutions raise ValueError is skipped, unless it is itself the inner command of a
    substitution being judged; a RecursionError from the reader is refused in either mode, since it can hide a
    package manager at any depth. A ValueError or RecursionError raised while judging an inner command (a NUL in a
    path, nesting too deep for the checks) is refused in either mode; any that escapes the guard's checks is refused
    by decide() and mode_packages(). Once the top-level command's inner commands, by every path its checks take
    (nested substitutions, eval, bash -c, env -C and -S, sudo -s), would be judged more than _BUDGET times, the line
    is refused, in either mode."""
    from dan.hooks.zone_guard.check_command import check_command   # here, not at the top: check_command calls this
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
        for here, sin in dict.fromkeys(pairs):
            for inner in inners:
                ctx.state.SUBSTITUTIONS_JUDGED += 1   # every inner command judged under any nested check_command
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
