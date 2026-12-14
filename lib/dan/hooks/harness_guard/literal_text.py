from dan.hooks.harness_guard.stand_ins import STAND_INS

_REAL = {ord(stand_in): c for c, stand_in in STAND_INS.items()}


def literal_text(text: str) -> str:
    """`text` with each stand-in quoted_literal put in turned back into the character it stands for."""
    return text.translate(_REAL)
