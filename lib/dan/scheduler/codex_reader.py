"""The readers the scheduler uses on a Codex seat's screen."""
from typing import Protocol

from dan.ports.scheduler import Screen


class CodexReader(Screen, Protocol):
    QUESTION: str
    CURSOR: str

    def known(self, screen: str) -> bool: ...
    def composer_ready(self, screen: str) -> bool: ...
    def trust_prompt(self, screen: str) -> bool: ...
