_SAY_FLAGS = {"codeteam": (), "codeteam2": ("--no-wake",), "ccdan": ()}
_POSITIONALS = 5


def _flag(cmd, word):
    return word == "--" or (len(word) > 2 and any(flag.startswith(word) for flag in _SAY_FLAGS[cmd]))


def text_slots(cmd: str, verb: str, args: list[str]) -> list[int]:
    """Indices of message operands in the arguments following the verb."""
    if (cmd, verb) == ("git", "commit"):
        stop = args.index("--") if "--" in args else len(args)
        return [i for i in range(1, stop) if args[i - 1] in ("-m", "--message")]
    if (cmd, verb) == ("ccwuji", "save"):
        return [0] if len(args) == 1 else []
    if cmd not in _SAY_FLAGS or verb != "say":
        return []
    operands = [i for i, word in enumerate(args) if not _flag(cmd, word)]
    return operands[_POSITIONALS:]
