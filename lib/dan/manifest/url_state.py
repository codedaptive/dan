from dan.manifest.network_url import network_url


def url_state(remote: str, url: str) -> tuple[bool, str]:
    if url == "":
        return False, f"empty remote {remote}: url is empty"
    if network_url(url):
        return True, f"network remote {remote}: {url}"
    return False, f"local remote {remote}: {url}"
