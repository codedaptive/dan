import os
import re


def herdr_session_name():
    """The herdr session this plugin command runs in, from its socket path (…/sessions/<name>/…)."""
    m = re.search(r"/sessions/([^/]+)/", os.environ.get("HERDR_SOCKET_PATH", ""))
    if m:
        return m.group(1)
    return os.environ.get("HERDR_SESSION") or "default"
