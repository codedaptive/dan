"""Whether a team pushes its saves, and why."""
from dan.manifest.network_url import network_url


def save_push_state(flag: bool, remote: str | None, url: str | None = None) -> tuple[bool, str]:
    """(on, reason). url is what the remote's name resolves to; None when the caller did not resolve it."""
    if not flag:
        return False, "save_push off"
    if remote is None:
        return False, "no remote"
    if remote.startswith((".", "/", "file://")) or ("/" in remote.partition(":")[0] and not url):
        return False, f"local remote {remote}: {remote}"
    if not url:
        return True, f"network remote {remote}"
    if network_url(url):
        return True, f"network remote {remote}: {url}"
    return False, f"local remote {remote}: {url}"
