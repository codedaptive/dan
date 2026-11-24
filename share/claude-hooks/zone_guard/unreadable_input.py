from zone_guard.config import PKG_ROUTE


def unreadable_input(e: Exception) -> str:
    """The refusal for an input the checks raised e on (ValueError: os met a NUL byte in a path; RecursionError: a
    command nested too deep), routed by PKG_ROUTE so every session prints it as its own text."""
    return PKG_ROUTE + (f"the guard cannot read the input ({type(e).__name__}: {e}): a path holding a NUL byte, "
                        "or a command nested too deep to judge; refused")
