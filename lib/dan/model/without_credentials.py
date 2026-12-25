"""A git remote without credentials: only a plain ssh or scp user is kept; a URL loses its query and fragment."""
import re

from dan.model.scheme_start import scheme_start

_PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_.-]{0,31}")


def _kept_user(credential: str) -> str:
    user = credential.partition(":")[0]
    return user + "@" if _PLAIN_NAME.fullmatch(user) else ""


def _without_query(location: str) -> str:
    return location.partition("?")[0].partition("#")[0]


def without_credentials(remote: str) -> str:
    scheme, separator, rest = remote.partition("://")
    if not separator or scheme_start(remote, len(scheme)) != 0:
        credential, at, location = remote.rpartition("@")
        host = _without_query(location)
        return _kept_user(credential) + (host if at and ":" not in host else location)
    userinfo, _, location = rest.rpartition("@")
    head = rest.partition("/")[0]
    if "/" not in location and ":" not in userinfo and "@" not in head:
        userinfo, location = "", rest
    user = _kept_user(userinfo) if scheme.lower() == "ssh" else ""
    return scheme + separator + user + _without_query(location)
