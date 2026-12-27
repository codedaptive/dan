def sed_scripts(options: list[tuple[str, str]]) -> tuple[list[int], bool]:
    """Script positions in options and whether a bare backup suffix makes the choice ambiguous."""
    if scripts := [i for i, (key, _) in enumerate(options) if key in ("e", "f")]:
        return scripts, False
    operands = [i for i, (key, _) in enumerate(options) if key == "operand"]
    suffix = ("i", "") in options or ("I", "") in options
    scripts = operands[:2 if suffix else 1]
    return scripts, len(scripts) > 1
