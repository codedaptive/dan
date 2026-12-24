from collections.abc import Mapping


_SECRET_AFFIXES = ("TOKEN", "KEY", "PASS", "SECRET", "CRED", "COOKIE", "DSN")
_SECRET_PARTS = ("PAT",)
_EXACT_EXEMPTIONS = {"ZONE_KEY_DIRS", "ZONE_TEST_KEY_VARS", "SSH_AUTH_SOCK"}
_EXEMPT_PREFIXES = ("GIT_AUTHOR_", "GIT_COMMITTER_")
_GIT_CONFIG_DROPS = {"GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS"}
_GIT_CONFIG_DROP_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


def _secret(name: str, affixes: tuple[str, ...], parts: tuple[str, ...]) -> bool:
    if name in _EXACT_EXEMPTIONS or name.startswith(_EXEMPT_PREFIXES):
        return False
    return any(
        part in parts or any(word in part for word in affixes)
        or ("AUTH" in part and part not in {"AUTHOR", "AUTHORS"})
        for part in name.upper().split("_")
    )


def job_env_keep(env: Mapping[str, str], affixes: tuple[str, ...] = (),
                 parts: tuple[str, ...] = ()) -> tuple[dict[str, str], list[str]]:
    affixes = _SECRET_AFFIXES + tuple(word.upper() for word in affixes)
    parts = _SECRET_PARTS + tuple(word.upper() for word in parts)
    kept = {}
    dropped = []
    for name, value in env.items():
        if name in _GIT_CONFIG_DROPS or name.startswith(_GIT_CONFIG_DROP_PREFIXES):
            continue
        if _secret(name, affixes, parts):
            dropped.append(name)
        else:
            kept[name] = value
    return kept, sorted(dropped)
