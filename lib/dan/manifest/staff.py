from collections.abc import Mapping

from dan.manifest.assistants_by_name import assistants_by_name


def staff(manifest: Mapping) -> list[str]:
    assistants = assistants_by_name(manifest)
    assistants.pop("orc", None)
    return ["orc", *(name for name, a in assistants.items() if not a.get("external"))]
