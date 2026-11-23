import re


def redirect_operator(t: str) -> bool:
    """True for a token split_redirects reads as one redirect operator, `&?>{1,2}[|&]?` or any token starting with
    `<`; each takes the next token as its target."""
    return bool(re.fullmatch(r"&?>{1,2}[|&]?", t)) or t.startswith("<")
