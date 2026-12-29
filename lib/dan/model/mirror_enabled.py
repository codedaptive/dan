"""Whether a mirror remote setting names a mirror: every value but exactly none."""


def mirror_enabled(remote: object) -> bool:
    return str(remote or "") != "none"
