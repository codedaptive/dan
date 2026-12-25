"""The patrol instructions, naming the heads remote where finished work's branches are deleted."""
from dan.model.patrol import TEXT
from dan.model.without_credentials import without_credentials


def patrol_text(heads_remote: str | None) -> str:
    clause = "(here)" if heads_remote == "none" else f"(here and on {without_credentials(heads_remote or 'origin')})"
    return TEXT.replace("(here and on GitHub)", clause)
