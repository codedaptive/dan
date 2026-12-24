from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .codex_api_error import codex_api_error
from .codex_compaction import codex_compaction
from .codex_draft import codex_draft
from .codex_permission_prompt import codex_permission_prompt
from .codex_retry_line import codex_retry_line
from .codex_status import codex_status
from .codex_trust_prompt import codex_trust_prompt

if TYPE_CHECKING:
    from dan.ports.scheduler import Screen


@dataclass(frozen=True)
class CodexScreen:
    """A Codex seat's Screen: Codex's own readers for its waits, errors and dialogs, base's for the rest."""

    base: Screen

    def status(self, text: str) -> str | None:
        return codex_status(text)

    def retry_line(self, text: str) -> str | None:
        return codex_retry_line(text)

    def compaction(self, text: str) -> str | None:
        return codex_compaction(text)

    def api_error(self, text: str) -> str | None:
        return codex_api_error(text)

    def permission_prompt(self, text: str) -> dict | None:
        return codex_permission_prompt(text)

    def trust_prompt(self, text: str) -> bool:
        return codex_trust_prompt(text)

    def plain(self, text: str) -> str:
        return self.base.plain(text)

    def exit_dialog(self, text: str) -> bool:
        return self.base.exit_dialog(text)

    def agent_view(self, text: str) -> str | None:
        return self.base.agent_view(text)

    def task_list_focused(self, text: str) -> bool:
        return self.base.task_list_focused(text)

    def draft(self, text: str) -> str | None:
        return codex_draft(text)

    def view_key(self, text: str) -> str | None:
        return self.base.view_key(text)

    def insert_mode(self, text: str) -> bool:
        return False
