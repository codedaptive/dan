from __future__ import annotations

from typing import ClassVar

from dan.landing.shared.commands import out
from dan.ports.landing import LandingPorts


class RewrittenJoin:
    """The work-order keys that let a verified replay's join be answered again without a new join call."""

    HEAD: ClassVar[str] = "rewritten_join_head"
    VERIFIED: ClassVar[str] = "rewritten_verified"

    @classmethod
    def already_joined(cls, ports: LandingPorts, rec: dict) -> bool:
        """A verified replay already joined, its two tips unmoved; otherwise its stale stamp is dropped."""
        if rec.get("joined") and cls.HEAD in rec and out(
            ports, rec["tree"], "rev-parse", "HEAD", rec["bookmark"]
        ).split() == [rec[cls.HEAD], rec.get("joined_tip")]:
            return True
        rec.pop(cls.HEAD, None)
        return False

    @classmethod
    def stamp(cls, ports: LandingPorts, rec: dict, warning: str | None) -> None:
        """Record the joined HEAD of a verified replay whose zone folder synced."""
        if rec.pop(cls.VERIFIED, False) and not warning:
            rec[cls.HEAD] = out(ports, rec["tree"], "rev-parse", "HEAD")
