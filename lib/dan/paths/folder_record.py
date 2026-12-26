import json

from dan.paths.wuji_folder_record import WujiFolderRecord

_KINDS = ("request", "zone", "attempt")


def folder_record(text: str) -> WujiFolderRecord:
    try:
        record = json.loads(text)
    except RecursionError as error:
        raise ValueError("JSON is nested too deeply") from error
    if not isinstance(record, dict):
        raise ValueError("not a JSON object")
    if record.get("kind") not in _KINDS:
        raise ValueError(f"its kind is not one of {', '.join(_KINDS)}")
    if not isinstance(record.get("zone"), str):
        raise ValueError("it names no zone")
    return WujiFolderRecord(
        kind=record["kind"],
        zone=record["zone"],
        work_order_paths=_listed_paths(record, "work_order_paths"),
        needed_paths=_listed_paths(record, "needed_paths"),
    )


def _listed_paths(record: dict[str, object], key: str) -> tuple[str, ...]:
    listed = record.get(key, [])
    if not isinstance(listed, list):
        raise ValueError(f"{key} is not a list")
    if not all(isinstance(path, str) for path in listed):
        raise ValueError(f"{key} holds a non-string")
    return tuple(listed)
