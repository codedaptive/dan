def long_pathspec(spec: str) -> str:
    if not spec.startswith(":") or spec.startswith(":("):
        return spec
    rest = spec[1:].lstrip("/!^")
    magic = spec[1:len(spec) - len(rest)]
    rest = rest.removeprefix(":")
    return f":(exclude){rest}" if set(magic) & {"!", "^"} else rest
