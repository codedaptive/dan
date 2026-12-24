from dan.runtime.doors.commands_parser import commands_parser


def codeteam_verbs() -> tuple[str, ...]:
    subcommands = next(action for action in commands_parser(None)._actions if action.dest == "cmd")
    return tuple(subcommands.choices)
