from dan.manifest.local_remote import local_remote


def checkpoint_remote_reason(manifest: dict) -> tuple[str | None, str | None]:
    if manifest.get("local_only"):
        return None, "local_only"
    name = str(manifest.get("heads_remote") or "").strip()
    if name == "none":
        return None, "heads_remote none"
    if local_remote(name):
        return None, f"local remote {name}"
    return name or "origin", None
