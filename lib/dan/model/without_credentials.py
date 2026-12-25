"""A git remote as it is shown: no password, token, query or fragment; a local path loses only its query and fragment.

A plain user name stays in the scp form and in an ssh URL with a single "@"; every other user is dropped.
"""
from dan.model.is_local_path import is_local_path
from dan.model.kept_user import kept_user
from dan.model.scheme_characters import SCHEME_CHARACTERS
from dan.model.scp_without_credentials import scp_without_credentials
from dan.model.without_query import without_query


def without_credentials(remote: str) -> str:
    scheme, separator, rest = remote.partition("://")
    if not separator or not scheme[:1].isalpha() or not SCHEME_CHARACTERS.issuperset(scheme):
        return without_query(remote) if is_local_path(remote) else scp_without_credentials(remote)
    userinfo, _, location = rest.rpartition("@")
    user = kept_user(userinfo) if scheme.lower() == "ssh" and "@" not in userinfo else ""
    return scheme + separator + user + without_query(location)
