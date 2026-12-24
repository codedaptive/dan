from dan.paths.moves import folder_kind


def roots_of_group(roots: list[str], group: str) -> list[str]:
    return [root for root in roots if folder_kind(f"{root.strip('/')}/x") in (None, group)]
