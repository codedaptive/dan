"""Inputs to one loop. Other teams share the machine turn records, never a mailbox or terminal."""
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .git import GitHistory, GitRefs, GitRemotes, GitWorktrees
from .herdr_app import HerdrApp
from .mailstore import MailStore
from .net import Net
from .panes import Panes
from .patrol import PatrolPorts
from .proc import Proc
from .terminals import Terminals


class SessionGit(GitHistory, GitRefs, GitWorktrees, GitRemotes, Protocol):
    """Read the local session repository with the session's search path."""


class Screen(Protocol):
    def plain(self, text: str) -> str: ...
    def exit_dialog(self, text: str) -> bool: ...
    def agent_view(self, text: str) -> str | None: ...
    def task_list_focused(self, text: str) -> bool: ...
    def permission_prompt(self, text: str) -> dict | None: ...
    def view_key(self, text: str) -> str | None: ...
    def retry_line(self, text: str) -> str | None: ...


class Transport(Protocol):
    def deliver(self, agent_name: str, text: str) -> bool: ...


class DocsQueue(Protocol):
    def docs_next(self, root: Path) -> dict | None: ...
    def docs_done(self, root: Path, job_id: int) -> None: ...
    def docs_landed(self, root: Path) -> list[dict]: ...
    def docs_review_on(self, manifest: dict) -> bool: ...
    def record_docs_review(self, root: Path, commit: str, report: Path) -> int | None: ...
    def note_docs_land(self, root: Path, squash: str, job: int | None, wo: str) -> None: ...


@dataclass(frozen=True)
class SchedulerPorts(PatrolPorts):
    session_git: SessionGit
    proc: Proc
    panes: Panes
    herdr_app: HerdrApp
    open_terminals: Callable[[Mapping[str, str]], Terminals | None]
    store: MailStore
    transport: Transport
    screen: Screen
    question: str
    docs_queue: Callable[[], DocsQueue]
    disk_free_gib: Callable[[Path], float | None]
    net: Net
    open_team: Callable
    model_turns: Callable[[], Path]
    resume_turn: Callable[[], Path]
    context: Callable[[str], str | None]
    child_env: Callable[[], dict[str, str]]
    sweep_script: str
