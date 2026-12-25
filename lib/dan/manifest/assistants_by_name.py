from collections.abc import Mapping


def assistants_by_name(manifest: Mapping) -> dict[str, Mapping]:
    return {a["name"]: a for a in manifest.get("assistants", ())}
