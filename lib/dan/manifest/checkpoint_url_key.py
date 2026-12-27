from dan.manifest.checkpoint_remote import checkpoint_remote


def checkpoint_url_key(manifest: dict) -> str | None:
    name = checkpoint_remote(manifest)
    if name is None or ":" in name:
        return None
    return f"remote.{name}.url"
