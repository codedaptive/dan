# Per command: the short option letter that flips it, its long option, and the shortest prefix of that long option
# getopt_long reads as it (ln: --s is also --suffix, so --sy; cp: --l names only --link).
_OPTION = {"ln": ("s", "--symbolic", 4), "cp": ("l", "--link", 3)}
# The short options of ln and cp that take a value (-S suffix, -t folder): the rest of a cluster is that value.
_VALUED = "St"


def _names(opt, letter, long, shortest):
    """Whether the option word opt is the command's flipping option, alone or in a cluster of short options."""
    if opt.startswith("--"):
        name = opt.partition("=")[0]
        return len(name) >= shortest and long.startswith(name)
    cluster = opt[1:]
    end = next((k for k, c in enumerate(cluster) if c in _VALUED), len(cluster))
    return letter in cluster[:end]


def hard_link(cmd, args):
    """Whether the command `cmd` with its raw `args` makes hard links: ln without -s or --symbolic, cp with -l or
    --link. Options are read before the first "--" (path_args drops them)."""
    if cmd not in _OPTION:
        return False
    end = args.index("--") if "--" in args else len(args)
    flipped = any(_names(a, *_OPTION[cmd]) for a in args[:end] if a.startswith("-") and a != "-")
    return flipped != (cmd == "ln")
