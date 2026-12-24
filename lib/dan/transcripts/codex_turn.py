from dataclasses import dataclass

from dan.transcripts.codex_tool_call import CodexToolCall


@dataclass(frozen=True)
class CodexTurn:
    context_tokens: int | None
    reply: str
    tool_calls: tuple[CodexToolCall, ...]
