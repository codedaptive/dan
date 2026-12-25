from dan.hooks.zone_guard.argument_commands import argument_commands


def config_commands(readable: str, after: list[str] | None
                    ) -> tuple[list[tuple[list[str], dict, list[str]]], bool]:
    commands, inside = argument_commands(readable, after=after)
    named = after is not None and not inside and len(commands) == 1 and len(" ".join(commands[0][0]).split()) == 1
    if commands and after and (commands[-1][2] or " split" not in commands[-1][1]):
        words, own, command = commands[-1]
        commands[-1] = (words + after, own, command)
    return commands + inside, named
