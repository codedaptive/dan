"""The one port to feature parent and child records."""
from typing import Literal, Protocol

from dan.landing.cleanup_pending import CleanupPending
from dan.landing.feature import Feature


class FeatureGraph(Protocol):
    def cut(self, child: str, parent: str, group: str, dependencies: tuple[str, ...]) -> None:
        """Name a child. Repeating an open child's cut changes nothing; any other repeat is refused."""

    def feature(self, parent: str) -> Feature: ...

    def add_dependency(self, child: str, producer: str) -> None: ...

    def close(self, child: str, clean_failed: str | Literal[False] = False) -> None:
        """Close a child, unless withdrawn; a clean_failed error leaves its cleanup pending. An id that is no
        child: no effect."""

    def cleanup_pending(self) -> tuple[CleanupPending, ...]: ...

    def cleanup_resolved(self, child: str) -> None:
        """Clear a pending cleanup; no effect when none is pending."""

    def result(self, child: str, revision: str, revision_of: dict[str, str]) -> None:
        """Record a child's result under its revision and the revisions of the producers its checks reach."""

    def evaluate(self, child: str, revision: str, revision_of: dict[str, str]) -> bool:
        """Whether the child's recorded result was made under exactly these revisions."""
