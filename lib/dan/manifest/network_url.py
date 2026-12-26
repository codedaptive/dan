def network_url(url: str) -> bool:
    return ":" in url.partition("/")[0] and not url.startswith("file://")
