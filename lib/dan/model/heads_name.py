"""The heads remote as it is shown: "origin" when unset, None when the team has none."""
from dan.model.without_credentials import without_credentials


def heads_name(value: str | None) -> str | None:
    if value == "none":
        return None
    return without_credentials(value or "origin")
