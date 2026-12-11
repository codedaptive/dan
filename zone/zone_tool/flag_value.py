"""The value after a flag in a flag list, or "" when the flag is absent."""


def flag_value(flags, name):
    return flags[flags.index(name) + 1] if name in flags else ""
