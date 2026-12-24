"""Inputs to one loop. Other teams share the machine turn records, never a mailbox or terminal."""
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .git import GitHistory, GitRefs, GitRemotes, GitWorktrees
from .mailstore import MailStore
from .net import Net
from .panes import Panes
from .patrol import PatrolPorts


class SessionGit(GitHistory, GitRefs, GitWorktrees, GitRemotes, Protocol):
    """Read the local session repository with the session's search path."""


class Screen(Protocol):
    def plain(self, text: str) -> str: ...
    def exit_dialog(self, text: str) -> bool: ...
    def agent_view(self, text: str) -> str | None: ...
    def task_list_focused(self, text: str) -> bool: ...
    def draft(self, text: str) -> str | None: ...
    def permission_prompt(self, text: str) -> dict | None: ...
    def api_error(self, text: str) -> str | None: ...
    def view_key(self, text: str) -> str | None: ...
    def insert_mode(self, text: str) -> bool: ...
    def retry_line(self, text: str) -> str | None: ...


class Transport(Protocol):
    def deliver(self, agent_name: str, text: str) -> None: ...


class DocsQueue(Protocol):
    def docs_next(self, root: Path) -> dict | None: ...
    def docs_done(self, root: Path, job_id: int) -> None: ...
    def docs_is_done(self, team_root: Path, job_id: int) -> bool: ...
    def docs_landed(self, root: Path) -> list[dict]: ...
    def docs_review_on(self, manifest: dict) -> bool: ...
    def record_docs_review(self, root: Path, commit: str, report: Path) -> int | None: ...


@dataclass(frozen=True)
class SchedulerPorts(PatrolPorts):
    git: SessionGit
    session_git: SessionGit
    panes: Panes
    store: MailStore
    transport: Transport
    screen: Screen
    own_paste: Callable[[str, str | None], bool]
    question: str
    docs_queue: Callable[[], DocsQueue]
    disk_free_gib: Callable[[Path], float | None]
    net: Net
    open_team: Callable
    model_turns: Callable[[], Path]
    resume_turn: Callable[[], Path]
    context: Callable[[str], str | None]
    child_env: Callable[[], dict[str, str]]
    mirror_script: str
