def dd_outputs(args: list[str]) -> list[str]:
    return [arg.removeprefix("of=") for arg in args if arg.startswith("of=")]
