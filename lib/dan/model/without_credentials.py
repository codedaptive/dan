"""A git remote's URL with any user name, password or token removed."""


def without_credentials(remote: str) -> str:
    scheme, separator, rest = remote.partition("://")
    authority = rest.partition("/")[0].partition("?")[0].partition("#")[0]
    return scheme + separator + rest[authority.rfind("@") + 1:]
