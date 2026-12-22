from collections.abc import Mapping


_SECRET_PARTS = ("TOKEN", "KEY", "PASS", "SECRET", "AUTH", "CRED", "COOKIE", "DSN")
_EXACT_EXEMPTIONS = {"ZONE_KEY_DIRS", "ZONE_TEST_KEY_VARS", "SSH_AUTH_SOCK"}
_EXEMPT_PREFIXES = ("GIT_AUTHOR_", "GIT_COMMITTER_")
_GIT_CONFIG_DROPS = {"GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS"}
_GIT_CONFIG_DROP_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


def job_env_keep(env: Mapping[str, str]) -> dict[str, str]:
    listed = set(env.get("ZONE_TEST_KEY_VARS", "").split())
    return {
        name: value
        for name, value in env.items()
        if name not in _GIT_CONFIG_DROPS
        and not name.startswith(_GIT_CONFIG_DROP_PREFIXES)
        and (
            name in _EXACT_EXEMPTIONS
            or name in listed
            or name.startswith(_EXEMPT_PREFIXES)
            or not any(part in name.upper() for part in _SECRET_PARTS)
        )
    }
