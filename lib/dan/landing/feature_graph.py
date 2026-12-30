from typing import Protocol

from dan.landing.feature_cleanup_pending import FeatureCleanupPending
from dan.landing.feature_view import FeatureView


class FeatureGraph(Protocol):
    """Parent and child records of a cross-zone feature, with their one-way dependencies."""

    def cut(self, id: str, *, parent: str | None = None, group: str | None = None,
            depends_on: tuple[str, ...] = ()) -> None:
        """Record a parent, or a child of `parent` in zone `group` naming existing siblings as producers."""

    def add_dependency(self, id: str, *, depends_on: str, at: str, actor: str,
                       evidence: str | None = None) -> None:
        """Add one producer, once, to an unfinished child, keeping its evidence and state."""

    def add_dependencies(self, id: str, *, depends_on: tuple[str, ...], at: str, actor: str,
                         evidence: str | None = None) -> None:
        """Add each producer as add_dependency does: all of them or, when one is refused, none."""

    def feature(self, parent: str) -> FeatureView:
        """Children sorted by id. A record read only in part raises instead of answering not ready."""

    def close(self, id: str, *, clean_failed: str | None = None) -> None:
        """Call once the zone push is read back, not at publication. A cleanup failure still closes."""

    def cleanup_pending(self) -> tuple[FeatureCleanupPending, ...]:
        """Closed children whose folder cleanup failed and is not yet resolved."""

    def cleanup_resolved(self, id: str, *, at: str, actor: str, evidence: str | None = None) -> None:
        """Clear a child's pending cleanup. Repeating it changes nothing."""
