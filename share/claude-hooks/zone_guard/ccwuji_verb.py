"""The verb of a `ccwuji` command, the word check_ccwuji and check_ccwuji_landing judge it by (SPEC-branch-flow-v5.5
§11, "What an agent runs")."""

# ccwuji's global options that take a value (also as --opt=value); --json takes none.
_VALUE_OPTIONS = ("--key", "--actor")


def ccwuji_verb(args: list[str]) -> str:
    """The first word of `args` that is neither an option nor the value of --key or --actor; "" when there is none."""
    i = 0
    while i < len(args):
        if args[i] in _VALUE_OPTIONS:
            i += 2
            continue
        if not args[i].startswith("-"):
            return args[i]
        i += 1
    return ""
