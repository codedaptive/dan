import re


def squash_spaces(pieces: list[tuple[bool, str]]) -> str:
    """Join scanned pieces: kept ones (strings, doc comments that hold code) verbatim; in code, a run of whitespace
    becomes one newline if it held one, else one space, so a removed comment line leaves no trace."""
    out_, code = [], []
    for keep, text in [*pieces, (True, "")]:
        if not keep:
            code.append(text)
            continue
        out_.append(re.sub(r"\s+", lambda m: "\n" if "\n" in m.group() else " ", "".join(code)))
        out_.append(text)
        code = []
    return "".join(out_).strip()


def line_end(text: str, i: int) -> int:
    end = text.find("\n", i)
    return len(text) if end < 0 else end
