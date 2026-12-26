"""The patrol instructions, naming the heads remote where finished work's branches are deleted."""
from dan.model.heads_name import heads_name
from dan.model.patrol import TEXT


def patrol_text(heads_remote: str | None) -> str:
    name = heads_name(heads_remote)
    clause = "(here)" if name is None else f"(here and on {name})"
    return TEXT.replace("(here and on the heads remote)", clause)
