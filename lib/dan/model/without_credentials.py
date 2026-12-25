"""A git remote without credentials: only a plain ssh or scp user stays, and a URL loses its query and fragment."""
import re

_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*")
_PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_.-]{0,31}")


def _kept_user(credential: str) -> str:
    user = credential.partition(":")[0]
    return user + "@" if _PLAIN_NAME.fullmatch(user) else ""


def _without_query(location: str) -> str:
    return location.partition("?")[0].partition("#")[0]


def without_credentials(remote: str) -> str:
    if remote.startswith(("/", "./", "../", "~")) and ":" not in remote.rpartition("@")[0]:
        return remote
    scheme, separator, rest = remote.partition("://")
    if not separator or not _SCHEME.fullmatch(scheme):
        credential, at, location = remote.rpartition("@")
        host = _without_query(location)
        return _kept_user(credential) + (host if at and ":" not in host else location)
    userinfo, _, location = rest.rpartition("@")
    head = rest.partition("/")[0]
    if "/" not in location and ":" not in userinfo and "@" not in head:
        userinfo, location = "", rest
    user = _kept_user(userinfo) if scheme.lower() == "ssh" else ""
    return scheme + separator + user + _without_query(location)
