def unread_value(value: str | None) -> bool:
    return value is None or "$" in value or "`" in value
