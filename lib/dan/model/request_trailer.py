def request_values(field: str) -> list[str]:
    return [value for part in field.replace("\x1f", "\n").split("\n") if (value := part.strip())]
