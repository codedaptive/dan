from dataclasses import dataclass


@dataclass(frozen=True)
class MootFailure:
    text: str
    kind: str = "error"
    caller: str | None = None
    reply_keys: tuple[str, ...] = ()
    reply_types: tuple[str, ...] = ()
    has_result: bool = False
    has_is_error: bool = False
    has_structured_content: bool = False
