_FLAG_OPTIONS = ("--json",)
_VALUE_OPTIONS = ("--key", "--actor")
_JOINED_OPTIONS = tuple(f"{option}=" for option in _VALUE_OPTIONS)


def ccwuji_words(args: list[str]) -> list[str]:
    """`args` from the first word that is not one of ccwuji's known global options (--json; --key and --actor with
    their value, separate or joined by "="); [] when there is none. As Wuji reads help, a `--help` or `-h` after --key
    or --actor is not its value but that first word. An option not known here is that first word too, since it may take
    the next word as its value: a caller judging the first word as a verb then fails closed."""
    i = 0
    while i < len(args):
        if args[i] in _VALUE_OPTIONS:
            i += 1 if args[i + 1:i + 2] in (["--help"], ["-h"]) else 2
        elif args[i] in _FLAG_OPTIONS or args[i].startswith(_JOINED_OPTIONS):
            i += 1
        else:
            return args[i:]
    return []
