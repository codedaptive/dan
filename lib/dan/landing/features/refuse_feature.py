from __future__ import annotations

from typing import NoReturn

from dan.landing.shared.commands import GATE
from dan.ports.landing import LandingPorts


def refuse_feature(ports: LandingPorts, message: str, rule: str | None = None) -> NoReturn:
    """Print message for a person and raise the refusal a caller maps without reading it (SPEC v5.5 §17A step 9): with
    a rule, exit 3 and .rule; with none, an absent order: exit 4 and .error "not-found", and no .rule."""
    ports.emit(message, file=ports.stderr())
    raise _FeatureRefusal(rule)


class _FeatureRefusal(SystemExit):
    def __init__(self, rule: str | None):
        super().__init__(4 if rule is None else GATE)
        if rule is None:
            self.error = "not-found"
        else:
            self.rule = rule
