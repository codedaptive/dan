from dan.paths.new_stored_names import NEW_STORED
from dan.paths.old_stored_names import OLD_STORED


def tool_made(made_by: object) -> bool:
    return made_by in (OLD_STORED.made_by, NEW_STORED.made_by)
