from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.commands_ahead import commands_ahead
from dan.hooks.zone_guard.glob_qualifier_commands import glob_qualifier_commands
from dan.hooks.zone_guard.multiple_commands import multiple_commands


def judge_glob_qualifiers(ctx, cmd, places, packages_only, envs, process, handed):
    """Judges the command of each zsh exec glob qualifier in `cmd` (glob_qualifier_commands) as a line of its own under
    each distinct (folder, stdin) of `places`, in first-seen order. A line holding a qualifier that cannot be read, or
    that runs a command by name, is refused."""
    try:
        bodies = glob_qualifier_commands(cmd)
    except ValueError as e:
        deny(f"the guard could not read the zsh glob qualifier `{e}` (it runs a command the guard cannot judge); name "
             "the files without the qualifier")
    if not bodies:
        return
    with commands_ahead(ctx, multiple_commands(cmd, len(bodies))):
        for body in bodies:
            for here, sin in dict.fromkeys(places):
                ctx.check_command(ctx, body, here, packages_only, envs, sin, process, handed)
