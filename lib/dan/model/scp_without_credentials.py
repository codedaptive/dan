"""An scp remote with no password, query or fragment, and its user only when that is a plain name."""
from dan.model.kept_user import kept_user
from dan.model.without_query import without_query


def scp_without_credentials(remote: str) -> str:
    credential, _, location = remote.rpartition("@")
    return kept_user(credential) + without_query(location)
