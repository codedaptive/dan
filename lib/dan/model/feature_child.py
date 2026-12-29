from typing import NamedTuple


class FeatureChild(NamedTuple):
    id: str
    group: str
    state: str
    dependencies: tuple[str, ...]
    unmet_dependencies: tuple[str, ...]
    cleanup_pending: bool
