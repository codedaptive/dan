import re

from .model_families import MODEL_FAMILIES


def model_family(model: object) -> str | None:
    if not isinstance(model, str):
        return None
    for name, row in MODEL_FAMILIES.items():
        if row["pattern"] is not None and re.fullmatch(row["pattern"], model):
            return name
    return None
