import json


def installed_plugins(record_text: str | None) -> dict | None:
    if record_text is None:
        return None
    try:
        record = json.loads(record_text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    plugins = record.get("plugins")
    return plugins if isinstance(plugins, dict) else None
