from dan.hooks.zone_guard.as_file import as_file


def path_args(args):
    """The words of a command's `args` it takes as files. Before the first "--", those not starting with "-" (a
    dash-led word there is an option). After it, every word through as_file, since "--" ends the options. "--"
    itself is none."""
    end = args.index("--") if "--" in args else len(args)
    return [a for a in args[:end] if a and not a.startswith("-")] + [as_file(a) for a in args[end + 1:]]
