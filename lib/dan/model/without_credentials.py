"""A git remote without credentials: ssh and scp keep the user, http and https also lose the query and fragment."""
import re

_USERINFO = re.compile(
    r"^(?:[^:/]*:(?s:.*)@(?=[^@/]*/[^@]*$)"
    r"|[^:/@]*:(?![0-9]*(?:/|$))[^@/]*/(?s:.*)@"
    r"|[^/]*@)"
)


def without_credentials(remote: str) -> str:
    scheme, separator, rest = remote.partition("://")
    if not separator:
        return re.sub(r"^([^:@/]*):.*@(?=[^@/]*:)", r"\1@", remote)
    if scheme.lower() == "ssh":
        return scheme + separator + _USERINFO.sub(lambda userinfo: userinfo[0][:-1].partition(":")[0] + "@", rest)
    location = _USERINFO.sub("", rest)
    if scheme.lower().endswith(("http", "https")):
        location = re.split(r"[?#]", location, maxsplit=1)[0]
    return scheme + separator + location
