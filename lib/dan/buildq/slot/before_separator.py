def before_separator(args: list[str]) -> list[str]:
    return args[:args.index("--")] if "--" in args else args
