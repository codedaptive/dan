from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason


def checkpoint_remote(manifest: dict) -> str | None:
    return checkpoint_remote_reason(manifest)[0]
