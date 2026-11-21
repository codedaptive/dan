# python_code: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

PY_DIRECTIVE = re.compile(r"type:|noqa|pragma|pylint:|mypy:|pyright:|ruff:|fmt:|isort:|yapf:|nosec|pyre-", re.I)
PY_CODING = re.compile(r"^[ \t\f]*#.*?coding[:=]")


def python_code(text: str) -> str:
    """Python's tokens without comments or the line breaks that end no statement. Docstrings are strings and stay;
    so does a comment a tool reads: a #! line, a coding line, type:, noqa, pragma and the linters' own."""
    kept = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.NL:
            continue
        if tok.type == tokenize.COMMENT and not (
                PY_DIRECTIVE.search(tok.string) or tok.start == (1, 0) and tok.string.startswith("#!")
                or tok.start[0] <= 2 and PY_CODING.match(tok.line)):
            continue
        kept.append(f"{tokenize.tok_name[tok.type]} {'' if tok.type == tokenize.NEWLINE else tok.string}")
    return "\n".join(kept)
