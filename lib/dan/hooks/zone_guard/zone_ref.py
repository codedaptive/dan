from dan.hooks.zone_guard.ref_name import ref_name
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_ZONE_PREFIXES = (
    "refs/heads/zone/", "heads/zone/", "zone/",
    "refs/heads/prior-", "heads/prior-", "prior-",
)
_GIT_GLOBS = str.maketrans("", "", "*?[]")


def zone_ref(word: str) -> bool:
    if shell_rewrites(word.translate(_GIT_GLOBS)):
        return True
    name = ref_name(word)
    if name.startswith("~"):
        return True
    glob = next((k for k, char in enumerate(name) if char in "*?["), None)
    if glob is not None:
        head = name[:glob]
        return any(head.startswith(prefix) or prefix.startswith(head) for prefix in _ZONE_PREFIXES)
    return name.startswith(_ZONE_PREFIXES)
