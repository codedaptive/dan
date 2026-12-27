from collections.abc import Mapping


def is_backporter(key: str, row: Mapping) -> bool:
    return str(row.get("role", key)).lower() == "backporter"
