from dan.paths.env_name import env_name


def cmd_env_names(args: list[str], *, ports) -> int:
    """Print one line of NAME=<the environment variable that carries it> words, in argument order."""
    print(" ".join(f"{name}={env_name(name)}" for name in args))
    return 0
