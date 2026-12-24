from dataclasses import dataclass


@dataclass(frozen=True)
class CodexToolCall:
    name: str
    input: dict
    text: str
