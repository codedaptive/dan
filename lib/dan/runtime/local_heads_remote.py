_LOCAL_PREFIXES = ("/", "./", "../", "~/", "file://")


def local_heads_remote(remote: str) -> bool:
    """Whether a heads_remote is a local path or a file:// URL, which means no heads remote."""
    return remote.strip().lower().startswith(_LOCAL_PREFIXES)
