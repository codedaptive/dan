"""Whether a run of a group takes a folder of a kind."""


def is_selected_kind(kind: str | None, group: str, kinds: bool) -> bool:
    return kind in ((group,) if kinds and group != "unit" else (None, group))
