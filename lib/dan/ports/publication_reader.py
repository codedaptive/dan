"""What landing observed about one request's publication."""
from typing import Literal, Protocol


class PublicationReader(Protocol):
    def observe(self, zone: str, request: str) -> (
        tuple[Literal["push-pending", "published", "failed"], str | None, str | None] | None
    ):
        """(state, step, reason) from landing, which alone is authoritative; None when it observed nothing.
        push-pending means the zone tests passed and the push awaits read-back. step and reason name a failure."""
        ...
