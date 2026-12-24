from collections.abc import Callable

from dan.landing.checks.layout_read import LAYOUT_FILE, read_layout
from dan.landing.checks.layout_reason import layout_reason
from dan.layout.layout_error import LayoutError
from dan.layout.place import place
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts


def _additions(ports: LandingPorts, repo: str, base: str, head: str, own: Callable[[], list[str]] | None) -> list[str]:
    git = ports.git_history
    added = [change.path for change in git.changes(repo, base, head, detect_moves=True)
             if change.status == "A" or change.status.startswith("R")]
    if own is None or (paths := own()) == ["."]:
        return added
    selected = set(git.changed_paths(repo, base, head, paths=tuple(paths)))
    return [path for path in added if path in selected]


def layout_refusals(
    ports: LandingPorts, repo: str, base: str, head: str, layout_revision: str,
    own: Callable[[], list[str]] | None = None, *, merge_base: bool = False,
) -> list[str]:
    """Judge new paths against the destination layout unless the change supplies its own."""
    git = ports.git_history
    try:
        if layout_revision != head and git.changed_paths(repo, base, head, paths=(LAYOUT_FILE,)):
            layout_revision = head
        layout = read_layout(ports, repo, layout_revision)
    except LayoutError as error:
        return [f"layout: {LAYOUT_FILE} at {layout_revision} is not valid: {error}"]
    if layout is None:
        return []
    if merge_base:
        bases = git.merge_bases(repo, base, head, first=True)
        if not bases:
            raise GitError(f"no merge base for {base} and {head}")
        base = bases[0]
    lines = []
    for path in _additions(ports, repo, base, head, own):
        placement = place(layout, path)
        if placement.output or not placement.inside:
            lines.append(f"layout: {path} {layout_reason(layout, path, placement)}")
    return lines
