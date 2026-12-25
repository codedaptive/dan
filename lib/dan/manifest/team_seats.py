from collections.abc import Mapping

from dan.manifest.assistants_by_name import assistants_by_name


def team_seats(manifest: Mapping) -> list[str]:
    return ["orc", *assistants_by_name(manifest)]
