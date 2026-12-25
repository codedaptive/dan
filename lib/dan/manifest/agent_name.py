import re

from dan.manifest.agent_name_legacy import _label, agent_name_legacy


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def agent_name(product: str, key: str) -> str:
    role, _, tail = key.rpartition("-")
    if role and _squash(tail) == _squash(product):
        return _label(product, role)
    return agent_name_legacy(product, key)
