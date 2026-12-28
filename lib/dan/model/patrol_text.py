"""Patrol instructions naming the heads remote and describing backups only when mirroring is enabled."""
from dan.model.heads_name import heads_name
from dan.model.patrol import BACKUP_CLAUSE, BACKUP_TEMPLATE, TEXT


def _backup_clause(mirror_on: bool, mirror_min: float) -> str:
    if not mirror_on:
        return ""
    if mirror_min == 60:
        return BACKUP_CLAUSE
    if mirror_min <= 0:
        return BACKUP_TEMPLATE.format(interval="", note=" (no scheduled push)")
    return BACKUP_TEMPLATE.format(interval=f" every {str(mirror_min).removesuffix('.0')} minutes", note="")


def patrol_text(heads_remote: str | None, mirror_on: bool = False, mirror_min: float = 60) -> str:
    name = heads_name(heads_remote)
    clause = "(here)" if name is None else f"(here and on {name})"
    text = TEXT.replace(BACKUP_CLAUSE, _backup_clause(mirror_on, mirror_min))
    return text.replace("(here and on the heads remote)", clause)
