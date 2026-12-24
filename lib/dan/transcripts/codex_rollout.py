from dataclasses import dataclass

from dan.transcripts.codex_tokens import CodexTokens


@dataclass(frozen=True)
class CodexRollout:
    thread_id: str | None
    cli_version: str | None
    model: str | None
    effort: str | None
    total: CodexTokens
    by_model: dict[str, CodexTokens]
