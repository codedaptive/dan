from typing import Protocol


class HcCore(Protocol):
    def ensure(self, session: str) -> bool:
        """Start the session's core when none answers. Return whether this call started one."""
        ...

    def stop(self, session: str) -> None: ...
