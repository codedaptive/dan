from dan.hooks.words.config import PKG_ROUTE


def unreadable_input(e: Exception) -> str:
    """The refusal for an input the checks raised e on (ValueError: most often a path os cannot read, holding a NUL
    byte or a character it cannot encode; RecursionError: a command nested too deep), routed by PKG_ROUTE so every
    session prints it as its own text."""
    return PKG_ROUTE + (f"the guard cannot read the input ({type(e).__name__}: {e}), such as a path holding a NUL "
                        "byte, an unclosed quote, backtick or here-doc, or a command nested too deep to judge; "
                        "refused: close every quote, backtick and here-doc, and remove NUL bytes and deep nesting")
