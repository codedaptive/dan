from dan.model.mirror_enabled import mirror_enabled


def mirror_on(manifest: dict | None, save_push: bool = False) -> bool:
    m = manifest or {}
    if save_push or m.get("local_only"):
        return False
    return mirror_enabled(m.get("mirror_remote"))
