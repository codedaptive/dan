"""Bring Ting's index up to date before one logical batch of Jin launches."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING

from dan.model.errors import ProcessError
from dan.model.jin_index_unavailable import JinIndexUnavailable
from dan.paths.env_name import env_name

if TYPE_CHECKING:
    from dan.ports.proc import Proc

_HANDOFF = env_name("CODETEAM_TING_SYNCED")
_CCTING = env_name("CODETEAM_CCTING")


class TingSync:
    """One batch: each real worktree path gets one sync attempt, and its outcome holds for every launch."""

    def __init__(self, proc: Proc, *, operation_id: str):
        self.proc, self.operation_id = proc, operation_id
        self._synced: set[str] = set()
        self._failed: dict[str, str] = {}
        self._lock = Lock()

    @classmethod
    def for_slot(cls, proc: Proc, env: dict[str, str], *, operation_id: str) -> TingSync:
        """A slot wrapper's batch: its parent's operation when env carries that parent's handoff."""
        parts = env.get(_HANDOFF, "").split("\n", 2)
        if len(parts) == 3 and parts[0] == str(os.getppid()):
            operation_id = parts[1]
        return cls(proc, operation_id=operation_id)

    def sync(self, root: Path, env: dict[str, str] | None = None) -> None:
        key = os.path.realpath(root)
        with self._lock:
            if key in self._failed:
                raise JinIndexUnavailable(self._failed[key])
            if key in self._synced:
                return
            ccting = (env or {}).get(_CCTING) or os.environ.get(_CCTING) or "ccting"
            try:
                result = self.proc.run([ccting, "sync"], cwd=str(root), env=env)
            except ProcessError as error:
                self._failed[key] = f"{ccting} sync in {root} could not run: {error}"
                raise JinIndexUnavailable(self._failed[key]) from error
            if result.returncode:
                detail = result.stderr[:500].decode(errors="replace").strip()
                self._failed[key] = f"{ccting} sync in {root} exited {result.returncode}: {detail}"
                raise JinIndexUnavailable(self._failed[key])
            # Ting 1.2 reports background indexing on stdout even with exit status 0.
            if b"Ting is building the index for " in result.stdout:
                self._failed[key] = f"{ccting} sync in {root}: index still building"
                raise JinIndexUnavailable(self._failed[key])
            self._synced.add(key)

    def launch(self, root: Path, env: dict[str, str] | None, *, slot: bool) -> dict[str, str] | None:
        """Sync root, then give the environment for one launch. Only a slot wrapper's carries a new handoff, which
        lets it skip syncing root again; an inherited one is never passed on."""
        child = dict(os.environ if env is None else env)
        if child.pop(_HANDOFF, None) is not None:
            env = child
        self.sync(root, env)
        return {**child, _HANDOFF: self._token(os.getpid(), root)} if slot else env

    def before_slot(self, root: Path, env: dict[str, str]) -> bool:
        """Remove any handoff from env, then sync unless it covered this launch. False means unavailable."""
        if env.pop(_HANDOFF, None) == self._token(os.getppid(), root):
            key = os.path.realpath(root)
            with self._lock:
                if key in self._failed:
                    return False
                self._synced.add(key)
                return True
        try:
            self.sync(root, env)
        except JinIndexUnavailable:
            return False
        return True

    def _token(self, pid: int, root: Path) -> str:
        return f"{pid}\n{self.operation_id}\n{os.path.realpath(root)}"
