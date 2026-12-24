from dataclasses import dataclass, fields


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


@dataclass(frozen=True)
class CodexTokens:
    input_tokens: int = 0
    cached_input_tokens: int = 0
    cache_write_input_tokens: int = 0
    output_tokens: int = 0
    reasoning_output_tokens: int = 0
    total_tokens: int = 0

    @classmethod
    def from_usage(cls, usage: dict) -> "CodexTokens":
        return cls(*(_count(usage.get(field.name)) for field in fields(cls)))

    def __add__(self, other: "CodexTokens") -> "CodexTokens":
        return CodexTokens(*(getattr(self, f.name) + getattr(other, f.name) for f in fields(self)))

    def __sub__(self, other: "CodexTokens") -> "CodexTokens":
        return CodexTokens(*(getattr(self, f.name) - getattr(other, f.name) for f in fields(self)))
