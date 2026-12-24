from typing import Never

from dan.model.team_memory_error import TeamMemoryError


class UnavailableMemory:
    def handoff(self, seat: str) -> Never:
        raise TeamMemoryError("unavailable")
