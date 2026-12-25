from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from dan.manifest.seat_display import seat_display
from dan.manifest.seat_home import seat_home
from dan.model.team import Session, Team
from .agent_name import agent_name


def external_seat(manifest: Team, product: str, root: Path, key: str, assistant: Mapping[str, object],
                  lanes: Collection[str], expand: Callable[[str], str | Path]) -> Session:
    home = seat_home(manifest, root, key, expand) if assistant.get("home") or assistant.get("worktree") else None
    return Session(key, seat_display(manifest, key, lanes), "staff", agent_name(product, key), root, home)
