"""Free text with every URL and scp remote in it rewritten by without_credentials; all other text is unchanged."""
import re

from dan.model.without_credentials import without_credentials

_SCHEME = r"[A-Za-z][A-Za-z0-9+.-]{0,31}://"
_AUTHORITY = rf"""(?:(?!{_SCHEME})[^\s"'`<>/])*"""
_JOINED_SCP = r"""[,;|][^\s"'`:/@,;|]+:[^\s"'`,;|]+@[^\s"'`:@/,;|]+:"""
_CHARACTER = rf"""(?:(?!{_SCHEME})(?!{_JOINED_SCP})[^\s"'`<>])"""
_SCP = rf"""(?<![^\s"'`/@,;|])[^\s"'`:/@,;|]+:[^\s"'`]+@[^\s"'`:@/]+:{_CHARACTER}*"""
_REMOTE = re.compile(rf"{_SCHEME}{_AUTHORITY}(?:/{_CHARACTER}*)?|{_SCP}")


def _scrubbed(match: re.Match[str]) -> str:
    token = match[0].rstrip(""".,);"'""")
    return without_credentials(token) + match[0][len(token):]


def text_without_credentials(text: str) -> str:
    return _REMOTE.sub(_scrubbed, text)
