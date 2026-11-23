import re

# The output redirect operators split_redirects reads as one token: `>`, `>>`, `>|`, `>&`, `&>`, `&>>`, ...
OUTPUT_OPERATOR = re.compile(r"&?>{1,2}[|&]?")


def redirect_operator(t: str) -> bool:
    """True for a token split_redirects reads as one redirect operator, an OUTPUT_OPERATOR or any token starting with
    `<`; each takes the next token as its target."""
    return bool(OUTPUT_OPERATOR.fullmatch(t)) or t.startswith("<")
