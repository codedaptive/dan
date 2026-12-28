from dan.manifest.checkpoint_remote_name import checkpoint_remote_name
from dan.manifest.local_remote import local_remote


def checkpoint_remote_reason(manifest: dict) -> tuple[str | None, str | None]:
    name = checkpoint_remote_name(manifest)
    if name is None:
        return None, "local_only" if manifest.get("local_only") else "heads_remote none"
    if local_remote(name):
        return None, f"local remote {name}"
    return name, None
