import re


def size_bytes(text):
    """An sccache size ("80G", "512M", "1T" or plain bytes) in bytes; sccache's K, M, G and T are binary."""
    m = re.fullmatch(r"\s*(\d+)\s*([KMGT]?)\s*", str(text or ""))
    return int(m[1]) * 1024 ** " KMGT".index(m[2] or " ") if m else None
