from dan.paths.moves import folder_kind


def group_of_path(rel: str) -> str:
    return folder_kind(rel) or "unit"
