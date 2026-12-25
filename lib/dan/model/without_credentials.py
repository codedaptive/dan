"""A git remote as it is shown: no password, token, query or fragment, and a local path (led by / or .) as it is.

A plain user name stays in the scp form and in an ssh URL with a single "@"; every other user is dropped.
"""
import re

from dan.model.url_starts import SCHEME_CHARACTERS

_PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_.-]{0,31}")


def _kept_user(credential: str) -> str:
    user = credential.partition(":")[0]
    return user + "@" if _PLAIN_NAME.fullmatch(user) else ""


def _without_query(location: str) -> str:
    return location.partition("?")[0].partition("#")[0]


def without_credentials(remote: str) -> str:
    if remote.startswith(("/", ".")):
        return remote
    scheme, separator, rest = remote.partition("://")
    if not separator or not scheme[:1].isalpha() or not SCHEME_CHARACTERS.issuperset(scheme):
        credential, _, location = remote.rpartition("@")
        return _kept_user(credential) + _without_query(location)
    userinfo, _, location = rest.rpartition("@")
    user = _kept_user(userinfo) if scheme.lower() == "ssh" and "@" not in userinfo else ""
    return scheme + separator + user + _without_query(location)
