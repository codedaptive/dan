from typing import Protocol


class FeatureResults(Protocol):
    """Each child's last check result, keyed by the inputs it was made under."""

    def result(self, child: str, revision: str, revision_of: dict[str, str]) -> None:
        """Record a child's result under its revision and the revisions of the producers its checks reach."""

    def evaluate(self, child: str, revision: str, revision_of: dict[str, str]) -> bool:
        """Whether the child's recorded result was made under exactly these revisions."""
