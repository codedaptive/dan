import re


def agent_name(product, key):
    """herdr agent names: [a-z][a-z0-9_-]{0,31}, unique per herdr server. A key that already ends in the
    team's name is not named twice (Bob, 2026-10-30: codegraph-designer, not codegraph-designer-codegraph)."""
    if key.lower().endswith("-" + product.lower()) and len(key) > len(product) + 1:
        key = key[:-(len(product) + 1)]
    s = re.sub(r"[^a-z0-9_-]+", "-", f"{product}-{key}".lower()).strip("-")
    if not s or not s[0].isalpha():
        s = "t-" + s
    return s[:32].rstrip("-")
