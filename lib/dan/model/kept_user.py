"""The user of a credential with its "@" when it is a plain name, else nothing; a password is always dropped."""
import re

_PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_.-]{0,31}")


def kept_user(credential: str) -> str:
    user = credential.partition(":")[0]
    return user + "@" if _PLAIN_NAME.fullmatch(user) else ""
