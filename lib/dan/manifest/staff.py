from collections.abc import Mapping


def staff(manifest: Mapping) -> list[str]:
    assistants = {a["name"]: a for a in manifest.get("assistants", [])}
    assistants.pop("orc", None)
    return ["orc", *(name for name, a in assistants.items() if not a.get("external"))]
