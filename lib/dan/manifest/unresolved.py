"""The value of a remote's url when the caller did not resolve it."""
from typing import Literal


class Unresolved:
    def __bool__(self) -> Literal[False]:
        return False


UNRESOLVED = Unresolved()
