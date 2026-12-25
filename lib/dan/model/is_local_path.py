"""Whether a remote with no scheme is a local path by git's rule: no ":", or a "/" before the first one."""


def is_local_path(remote: str) -> bool:
    head, colon, _ = remote.partition(":")
    return not colon or "/" in head
