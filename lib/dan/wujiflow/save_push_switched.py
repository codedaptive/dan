from __future__ import annotations

from typing import TYPE_CHECKING

from dan.wujiflow.save_push_answer import save_push_answer

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def save_push_switched(git: GitRemotes, repo: str, manifest: dict) -> bool:
    return save_push_answer(git, repo, manifest)[1]
