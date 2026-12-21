"""Inputs and output sinks supplied to a codeteam2 invocation."""
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .clock import Clock
from .files import Files
from .git import GitWorktrees
from .proc import Proc


class Channels(Protocol):
    assistants: dict
    links: list[str]

    def managed(self, name: str) -> bool: ...
    def assistant_channel(self, name: str) -> Path: ...
    def assistant_links(self, name: str) -> list[str]: ...
    def assistant_link_channel(self, name: str, team: str) -> Path: ...
    def link_channel(self, other: str) -> Path: ...


def _this_machine(manifest: str) -> str | None:
    return None


@dataclass(frozen=True)
class CommandPorts:
    files: Files
    clock: Clock
    proc: Proc
    git: GitWorktrees
    env: Mapping[str, str]
    inbox: Path
    out: Callable
    err: Callable
    open_team: Callable
    channels: Callable[[object], Channels]
    record_wait: Callable
    post: Callable
    zone_folders: Callable
    someone_inside: Callable
    route_away: Callable
    destination: Callable[[str], str | None] = _this_machine
