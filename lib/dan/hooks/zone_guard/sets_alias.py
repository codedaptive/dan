def sets_alias(key: str, name: str) -> bool:
    return key == f"alias.{name.lower()}"
