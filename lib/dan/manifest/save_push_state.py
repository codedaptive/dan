"""Whether a team pushes its saves, and why."""
from typing import Literal

from dan.manifest.local_remote import local_remote
from dan.manifest.network_url import network_url


class Unresolved:
    def __bool__(self) -> Literal[False]:
        return False


UNRESOLVED = Unresolved()


def save_push_state(flag: bool, remote: str | None,
                    url: str | None | Unresolved = UNRESOLVED) -> tuple[bool, str]:
    """(on, reason). url is what the remote's name resolves to: omitted when the caller did not resolve it,
    None when it was resolved and git has no such remote."""
    if not flag:
        return False, "save_push off"
    if remote is None:
        return False, "no remote"
    if local_remote(remote) or ("/" in remote.partition(":")[0] and not url):
        return False, f"local remote {remote}: {remote}"
    if url is None and ":" not in remote:
        return False, f"missing remote {remote}: no such remote"
    if not url:
        return True, f"network remote {remote}"
    if network_url(url):
        return True, f"network remote {remote}: {url}"
    return False, f"local remote {remote}: {url}"
