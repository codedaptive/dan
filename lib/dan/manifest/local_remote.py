def local_remote(value: str) -> bool:
    """True for a local path (./, ../, /, ~) or a file:// URL: not a remote on another machine."""
    return value.startswith((".", "/", "~", "file://"))
