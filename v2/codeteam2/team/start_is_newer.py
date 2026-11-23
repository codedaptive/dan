"""start_is_newer: whether a saved session record holds a later start than the in-memory one."""


def start_is_newer(saved: dict, rec: dict) -> bool:
    """Shared so keep_disk_writes' skip uses exactly merge_starts' test, or a newer start is split again."""
    return (saved.get("starting_at") or 0) > (rec.get("starting_at") or 0)
