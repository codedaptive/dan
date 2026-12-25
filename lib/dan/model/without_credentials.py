"""A git remote without credentials: ssh and scp keep the user, http and https also lose the query and fragment."""
import re


def without_credentials(remote: str) -> str:
    scheme, separator, rest = remote.partition("://")
    if not separator:
        return re.sub(r"^([^:@/]*):[^/]*@(?=[^@/]*:)", r"\1@", remote)
    if scheme.lower() == "ssh":
        return scheme + separator + re.sub(r"^([^:/?#]*):[^/?#]*@", r"\1@", rest)
    location = re.sub(r"^[^/?#]*@", "", rest)
    if scheme.lower() in ("http", "https"):
        location = re.split(r"[?#]", location, maxsplit=1)[0]
    return scheme + separator + location
