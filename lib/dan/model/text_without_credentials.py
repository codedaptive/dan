"""Free text with every URL and scp remote in it rewritten by without_credentials; all other text is unchanged."""
import re

from dan.model.without_credentials import without_credentials

_REMOTE = re.compile(
    r"""[A-Za-z][A-Za-z0-9+.-]*://[^\s"'`<>]+"""
    r"""|[^\s"'`:/@]+:[^\s"'`@/]+@[^\s"'`:@/]+:[^\s"'`<>]*"""
)


def _scrubbed(match: re.Match[str]) -> str:
    token = match[0].rstrip(""".,);"'""")
    return without_credentials(token) + match[0][len(token):]


def text_without_credentials(text: str) -> str:
    return _REMOTE.sub(_scrubbed, text)
