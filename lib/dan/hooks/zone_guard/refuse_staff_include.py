from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.refuse_git_include import refuse_git_include


def refuse_staff_include(ctx, args: list[str], i: int, envs: dict[str, str]) -> None:
    if read_only_seat(ctx):
        refuse_git_include(args, i, envs)
