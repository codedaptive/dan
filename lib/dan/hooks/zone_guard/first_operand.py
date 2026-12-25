def first_operand(args: list[str]) -> str | None:
    """The first of `args` that is not an option; None when each one is."""
    return next((word for word in args if not word.startswith("-")), None)
