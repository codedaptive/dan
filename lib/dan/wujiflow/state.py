"""Git-common-dir state. A holder record is valid only while its inode is locked."""
import json
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from dan.model.errors import GitError, JjError
from dan.model.history import (
    SQUASH_COMMIT_PREFIX,
    SQUASH_PREFIX,
    STATE_FOLDER,
    ZIT_LOCK_PREFIX,
)


def is_file(self, path):
    try:
        return self.files.info(path).is_file
    except OSError:
        return False


def zone_file(self, repo, prefix, zone, suffix=""):
    state = Path(repo) / STATE_FOLDER[self.history()]
    if self.is_file(state):
        try:
            common = self.git.git_dir(repo, common=True)
        except GitError:
            common = ""
        if common:
            state = Path(common)
    return state / f"{prefix}{quote(zone, safe='')}{suffix}"


def squash_recorded(self, repo, zone):
    path = self.zone_file(repo, SQUASH_PREFIX, zone)
    if self.is_file(path):
        return self.files.read_text(path).strip() or None
    return None


def record_commit(self, repo, zone, answer, *, record_change=False):
    change = answer["change_id"]
    if record_change:
        self.files.write_text(self.zone_file(repo, SQUASH_PREFIX, zone), change + "\n")
    record = self.zone_file(repo, SQUASH_COMMIT_PREFIX, zone)
    self.files.write_atomic(record, f"{change} {answer['commit']}\n", mode=0o600)


@contextmanager
def exclusive(self, path, *, wait=True):
    token = self.files.lock(path, timeout=None if wait else 0, mode=0o666)
    if token is None:
        yield False
        return
    try:
        try:
            pid, command = self.holder()
            self.files.write_locked(token, json.dumps({
                "pid": pid, "command": command, "since": int(self.clock.now())
            }) + "\n")
            yield True if not wait else None
        finally:
            self.files.write_locked(token, b"")
    finally:
        self.files.unlock(token)


@contextmanager
def zit_lock(self, repo, zone, *, lock=None, wait=True):
    if not zone:
        raise ValueError("a zone name is required")
    path = self.zone_file(repo, ZIT_LOCK_PREFIX, zone, ".lock")
    if not self.files.is_dir(path.parent):
        raise JjError(f"no git repository at {repo}")
    with (lock(path) if lock else self.exclusive(path, wait=wait)) as taken:
        if not wait and not taken:
            raise JjError(f"the ZIT lock of zone {zone} is held by another holder")
        yield
