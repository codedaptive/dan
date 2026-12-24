from .program_name import program_name


def command_name(tool: str = "codeteam") -> str:
    return program_name(tool).partition(" ")[0]
