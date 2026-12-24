from dan.paths.new_stored_names import NEW_STORED
from dan.paths.old_stored_names import OLD_STORED


def tool_trailer(message: str) -> bool:
    lines = message.splitlines()
    return any(f"Made-By: {names.made_by}" in lines for names in (OLD_STORED, NEW_STORED))
