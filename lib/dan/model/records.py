"""The fields shared readers use. JSON and TOML records stay ordinary dictionaries."""
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import NamedTuple, NotRequired, TypedDict


class Order(NamedTuple):
    """A work order's name, its commits not on landing (newest first) and when it was cut."""
    wo: str
    commits: Sequence[str]
    cut: datetime


class Hold(TypedDict):
    at: str
    because: str
    by: NotRequired[str]


class Request(TypedDict):
    wo: str
    tree: str
    zone: str
    queued: NotRequired[str]
    held: NotRequired[Hold]
    cut: NotRequired[str]


class ReceiptTests(TypedDict, total=False):
    list: str
    earlier_list: str


class Receipt(TypedDict, total=False):
    tests: ReceiptTests


class Finding(TypedDict, total=False):
    kind: str
    state: str
    test: str
    by: str
    severity: str
    where: str
    what: str


class QueueEntry(TypedDict, total=False):
    hold: Hold
    review: str
    integration: str
    wo: str
    base: str
    zones: list[str]
    files: list[str]


class TranscriptRecord(TypedDict, total=False):
    type: str
    subtype: str
    isCompactSummary: bool
    isSidechain: bool
    message: dict
    timestamp: str


@dataclass
class Scan:
    calls: dict = field(default_factory=dict)       # tool_use id -> (its record, its tool_use block)
    results: dict = field(default_factory=dict)     # tool_use id -> its result's text
    launched: list = field(default_factory=list)    # ("command" | "helper", task or agent id, tool_use id)
    finished: set = field(default_factory=set)      # task ids a notification shows finished
    handback: bool = False
    last: TranscriptRecord | None = None                        # the last record
    answered: bool = False                          # the last turn is an answer: see _opens_turn
    last_message: TranscriptRecord | None = None                # the last user or assistant record
