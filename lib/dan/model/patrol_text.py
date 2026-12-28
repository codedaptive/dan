"""Patrol instructions naming the heads remote and describing backups only when mirroring is enabled."""
from dan.model.heads_name import heads_name
from dan.model.patrol import TEXT


def patrol_text(heads_remote: str | None, mirror_on: bool = False) -> str:
    name = heads_name(heads_remote)
    clause = "(here)" if name is None else f"(here and on {name})"
    text = TEXT.replace("(here and on the heads remote)", clause)
    if mirror_on:
        return text
    return text.replace(
        "; live work's are copied hourly to refs/backup/* on the backup mirror, never pushed to its branches", "")
