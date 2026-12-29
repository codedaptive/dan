"""One child request of a feature."""
from dataclasses import dataclass


@dataclass(frozen=True)
class FeatureChild:
    id: str
    group: str
    state: str
    dependencies: tuple[str, ...]
    unmet_dependencies: tuple[str, ...]
    cleanup_pending: bool
