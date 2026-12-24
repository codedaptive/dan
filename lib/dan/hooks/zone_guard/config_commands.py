from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.argument_commands import argument_commands


def config_commands(readable: str, after: list[str] | None, *, rebuild: bool = True
                    ) -> tuple[list[tuple[list[str], dict, list[str]]], bool]:
    commands, inside = argument_commands(readable, after=after)
    named = after is not None and not inside and len(commands) == 1 and len(commands[0][0].split()) == 1
    parsed = [(segment.split(), own, command) for segment, own, command in commands + inside]
    if rebuild and commands and after and commands[-1][2]:
        last = len(commands) - 1
        words = parsed[last][0] + list(after)
        parsed[last] = (words, *strip_prefix(words))
    return parsed, named
