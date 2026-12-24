from dan.paths.new_stored_names import NEW_STORED

from .is_director import is_director


def may_ask(manifest: dict, me: str) -> bool:
    if me in ("", NEW_STORED.sender):
        return True
    has_designer = False
    for assistant in manifest.get("assistants", []):
        designer = assistant.get("role") == "designer"
        if assistant.get("name") == me and (designer or is_director(assistant)):
            return True
        has_designer |= designer
    return not has_designer and me in ("orc", manifest.get("orc_name", ""))
