from collections.abc import Mapping

from dan.manifest.seat_agents import seat_agents
from dan.model.memory_levels import MEMORY_LEVELS
from dan.model.team_memory_error import TeamMemoryError


def _checked(seat: str, settings: object, policy: Mapping[str, object]) -> dict[str, str]:
    if not isinstance(settings, Mapping):
        raise TeamMemoryError(f"{seat}: invalid memory-access table")
    result = {}
    for key, value in settings.items():
        ranks = MEMORY_LEVELS.get(key, {})
        if not isinstance(value, str) or value not in ranks:
            raise TeamMemoryError(f"{seat}: invalid memory-access setting {key}")
        maximum = policy.get(key)
        if ranks[value] > (ranks.get(maximum, 0) if isinstance(maximum, str) else 0):
            raise TeamMemoryError(f"{seat}: memory-access {key} exceeds policy")
        result[key] = value
    return result


class ManifestSeatRoles:
    def __init__(self, manifest: Mapping, table: Mapping[str, Mapping[str, object]]) -> None:
        self._roles = seat_agents(manifest)
        self._narrowing: dict[str, dict[str, str]] = {}
        for assistant in manifest.get("assistants", []):
            seat = assistant["name"]
            self._narrowing[seat] = _checked(
                seat, assistant.get("memory-access", {}), table.get(assistant.get("agent"), {}))

    def role(self, seat: str) -> str | None:
        return self._roles.get(seat)

    def narrowing(self, seat: str) -> Mapping[str, str]:
        return self._narrowing.get(seat, {})
