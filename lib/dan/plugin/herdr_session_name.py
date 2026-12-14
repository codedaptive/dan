import re


def herdr_session_name(ports):
    """The herdr session this plugin command runs in, from its socket path (…/sessions/<name>/…)."""
    m = re.search(r"/sessions/([^/]+)/", ports.environ.get("HERDR_SOCKET_PATH", ""))
    if m:
        return m.group(1)
    return ports.environ.get("HERDR_SESSION") or "default"
