def checkpoint_remote_name(manifest: dict) -> str | None:
    if manifest.get("local_only"):
        return None
    name = str(manifest.get("heads_remote") or "").strip()
    if name == "none":
        return None
    return name or "origin"
