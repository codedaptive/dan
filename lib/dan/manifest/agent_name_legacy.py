import re


def _label(product: str, key: str) -> str:
    s = re.sub(r"[^a-z0-9_-]+", "-", f"{product}-{key}".lower()).strip("-")
    if not s or not s[0].isalpha():
        s = "t-" + s
    return s[:32].rstrip("-")


def agent_name_legacy(product: str, key: str) -> str:
    if key.lower().endswith("-" + product.lower()) and len(key) > len(product) + 1:
        key = key[:-(len(product) + 1)]
    return _label(product, key)
