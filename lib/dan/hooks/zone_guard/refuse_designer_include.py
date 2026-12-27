from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.refuse_git_include import refuse_git_include


def refuse_designer_include(ctx, args: list[str], i: int) -> None:
    if designer_seat(ctx):
        refuse_git_include(args, i, {})
