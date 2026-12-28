"""History results, refusal outcomes and the state shared by landing, patrol and the deck."""
from dataclasses import dataclass, field
from enum import StrEnum


class Refusal(StrEnum):
    BUSY = "busy"
    ORIGIN_MOVED = "origin-moved"
    ZONE_HELD = "zone-held"
    FOLDER_FAILED = "folder-failed"
    REFUSED = "refused"
    EVIDENCE_MISSING = "evidence-missing"
    NO_CONFIG = "no-config"
    FOLDER_NOT_MOVED = "folder-not-moved"
    FILES_WRITTEN = "files-written"
    STILL_MARKED = "still-marked"
    FAILED = "failed"
    ZONE_PAUSED = "zone-paused"
    CONFLICT = "conflict"
    CONFLICTED = "conflicted"
    NOTHING_TO_SQUASH = "nothing-to-squash"
    NO_REMOTE = "no-remote"
    REMOTE_DIVERGED = "remote-diverged"
    PUSH_REFUSED = "push-refused"
    REMOTE_UNREACHABLE = "remote-unreachable"
    PUSH_FAILED = "push-failed"
    CHECK_MISMATCH = "check-mismatch"
    TIMEOUT = "timeout"
    CHECKED_OUT = "checked-out"


# The folder that holds the ZIT locks, squash records and commit records, keyed by history(): ccwuji keeps no .jj, so
# they live in .git, or for a git worktree (whose .git is a file) in the main repository's common git folder.
STATE_FOLDER = {"ccwuji": ".git"}
LOCK_NAME = "codeteam-folder-add.lock"
# Per-zone files in the STATE_FOLDER: the ZIT lock, the change ID of the zone's last squash (the S-2 record), and that
# squash's change ID and current commit ID (the commit record).
ZIT_LOCK_PREFIX = "codeteam-zit-"
SQUASH_PREFIX = "codeteam-squash-"
# Must not start with SQUASH_PREFIX: dan.patrol.squash_held reads every file with that prefix in the
# state folder as a change-ID record.
SQUASH_COMMIT_PREFIX = "codeteam-commit-"


@dataclass(frozen=True)
class JoinResult:
    status: str
    conflicts: dict
    warning: str | None = None
    outcome: str | None = field(default=None, compare=False)
    message: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Squash:
    change_id: str
    commit_id: str
    conflicted: bool


@dataclass(frozen=True)
class MergeCheck:
    clean: bool
    paths: tuple


@dataclass(frozen=True)
class Landing:
    landed: bool
    position: str | None  # integration's commit ID after the landing, None when it did not land
    conflicts: tuple  # paths still conflicted after the union step
    resolved: tuple  # paths the union step resolved
    settled: tuple = ()  # the receipt files ccwuji's land settled (ccwuji 0.9.3's `settled`; () on 0.9.1 and on a conflict)


@dataclass(frozen=True)
class ZoneMove:
    status: str  # "moved", "later" (ZIT lock or ccwuji join lock held), "conflicted" (the move refused, the zone left
    # in place), "refused" (ccwuji refused the after-publish, exit 3; the zone was not moved; error carries ccwuji's
    # text) or "failed"
    conflicts: dict  # commit ID -> the files to resolve, oldest commit first: the commit whose replay conflicts and its
    # files ("conflicted"), or the old squash commit and its files ("moved" with squash "conflicted"); "failed" when
    # ccwuji stopped the zone's folder keeps either. Empty otherwise
    squash: str | None  # None, "unchanged", "changed", "conflicted" or "pending"
    squash_commit: str | None
    error: str | None
