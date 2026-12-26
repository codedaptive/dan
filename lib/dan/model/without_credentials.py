"""A git remote as it is shown: no password, token, query or fragment.

A local path drops everything up to its last "@", then everything from its first "?" or "#". A plain user name
stays in the scp form and in an ssh URL with a single "@"; every other user is dropped. A URL whose scheme is not
ssh, git, http, https, ftp, ftps, file, git+ssh or ssh+git prints no scheme, only what follows its last "@".
"""
from dan.model.is_local_path import is_local_path
from dan.model.kept_user import kept_user
from dan.model.scheme_characters import SCHEME_CHARACTERS
from dan.model.scp_without_credentials import scp_without_credentials
from dan.model.without_query import without_query

_KEPT_SCHEMES = frozenset({"ssh", "git", "http", "https", "ftp", "ftps", "file", "git+ssh", "ssh+git"})


def _holds_userinfo(location: str) -> bool:
    authority = location.partition("/")[0].rpartition("]")[2]
    _, colon, port = authority.rpartition(":")
    return authority.count(":") > 1 or bool(colon and port) and not (port.isascii() and port.isdigit())


def without_credentials(remote: str) -> str:
    scheme, separator, rest = remote.partition("://")
    if not separator or not scheme or not SCHEME_CHARACTERS.issuperset(scheme):
        if is_local_path(remote):
            return without_query(remote.rpartition("@")[2])
        return scp_without_credentials(remote)
    userinfo, at, location = rest.rpartition("@")
    location = without_query(location)
    if not at and _holds_userinfo(location):
        location = ""
    if scheme.lower() not in _KEPT_SCHEMES:
        return location
    user = kept_user(userinfo) if scheme.lower() == "ssh" and "@" not in userinfo else ""
    return scheme + separator + user + location
