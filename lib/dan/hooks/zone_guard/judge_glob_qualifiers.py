from dan.hooks.words.deny import deny
from dan.hooks.zone_guard import judge_substitutions
from dan.hooks.zone_guard.commands_ahead import commands_ahead
from dan.hooks.zone_guard.glob_qualifier_commands import glob_qualifier_commands
from dan.hooks.zone_guard.glob_unread import GlobUnread
from dan.hooks.zone_guard.multiple_commands import multiple_commands
from dan.hooks.zone_guard.spend_judgement import spend_judgement


def judge_glob_qualifiers(ctx, cmd, places, packages_only, envs, process, handed):
    """Judge each zsh exec glob body under each distinct (folder, stdin) in first-seen order, charging the
    substitution budget for each judgement. Refuse by-name commands and unreadable lists reported by the reader."""
    try:
        bodies = glob_qualifier_commands(cmd)
    except GlobUnread as e:
        if e.by_name:
            deny(f"the zsh glob qualifier `{e}` runs a command by name; name the files without the qualifier")
        deny(f"the guard could not read the zsh glob qualifier `{e}`; name the files without the qualifier")
    if not bodies:
        return
    earlier = multiple_commands(cmd, qualifier=True)
    for index, body in enumerate(bodies):
        with commands_ahead(ctx, earlier or index > 0):
            for here, sin in dict.fromkeys(places):
                spend_judgement(ctx, judge_substitutions._BUDGET)
                ctx.check_command(ctx, body, here, packages_only, envs, sin, process, handed)
