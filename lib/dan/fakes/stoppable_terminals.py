from typing import Protocol


class StoppableTerminals(Protocol):
    def down(self) -> None: ...

    def restart(self) -> None: ...
