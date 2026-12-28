from dan.hooks.zone_guard.unread_value import unread_value


def sets_alias(key: str, name: str) -> bool:
    return unread_value(key) or key == f"alias.{name.lower()}"
