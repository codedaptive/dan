"""Whether a team pushes its saves, and why."""
from dan.manifest.local_remote import local_remote
from dan.manifest.network_url import network_url
from dan.manifest.unresolved import UNRESOLVED, Unresolved


def save_push_state(flag: bool, remote: str | None,
                    url: str | None | Unresolved = UNRESOLVED, *,
                    checkpoint_cause: str | None = None) -> tuple[bool, str]:
    """(on, reason). url is what the remote's name resolves to: omitted when the caller did not resolve it,
    None when it was resolved and git has no such remote. checkpoint_cause is the cause from
    checkpoint_remote_reason. When remote is None, a "local remote <name>" cause is the reason."""
    if not flag:
        return False, "save_push off"
    if remote is None:
        if isinstance(checkpoint_cause, str) and checkpoint_cause.startswith("local remote"):
            return False, checkpoint_cause
        return False, "no remote"
    if local_remote(remote):
        return False, f"local remote {remote}: {remote}"
    if url is None and ":" not in remote:
        return False, f"missing remote {remote}: no such remote"
    if url is None and "/" in remote.partition(":")[0]:
        return False, f"local remote {remote}: {remote}"
    if not isinstance(url, str):
        return True, f"network remote {remote}"
    if url == "":
        return False, f"empty remote {remote}: url is empty"
    if network_url(url):
        return True, f"network remote {remote}: {url}"
    return False, f"local remote {remote}: {url}"
