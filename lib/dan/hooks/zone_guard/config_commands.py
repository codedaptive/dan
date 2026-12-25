from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.lone_word import lone_word


def config_commands(readable: str, after: list[str] | None
                    ) -> tuple[list[tuple[list[str], dict, list[str]]], bool]:
    commands, inside = argument_commands(readable, after=after)
    named = after is not None and not inside and lone_word(commands)
    if commands and after:
        words, own, command = commands[-1]
        commands[-1] = (words + after, own, command)
    return commands + inside, named
