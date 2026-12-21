import re
from collections.abc import Callable
from pathlib import Path

_RECEIPT = re.compile(r"validation/jin/[^/]+/(?:[0-9a-f]{16}\.json|tests-[0-9a-f]{16}\.txt)")


def removed_passing(
    tree: str | Path,
    files: list[str],
    *,
    exists: Callable[[Path], bool],
    is_link: Callable[[Path], bool],
    proven: Callable[[str | Path], bool],
) -> set[str]:
    root = Path(tree)
    removed = {
        name for name in files
        if _RECEIPT.fullmatch(name) and not exists(root / name) and not is_link(root / name)
    }
    return removed if removed and proven(tree) else set()
