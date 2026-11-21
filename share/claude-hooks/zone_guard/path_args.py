def path_args(args):
    return [a for a in args if a and not a.startswith("-")]
