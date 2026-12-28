DEFAULT_PLATFORM = "macos"


def row_platform(row: dict) -> str:
    return row.get("platform", DEFAULT_PLATFORM)
