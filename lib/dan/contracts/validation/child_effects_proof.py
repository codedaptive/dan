from pathlib import Path

import pytest


def child_effects_proof(root: Path, estate: Path, before: frozenset[Path], after: frozenset[Path]) -> None:
    created = after - before
    if estate not in created:
        pytest.fail(f"Scratch children did not create estate {estate}")
    if not any(path.is_relative_to(root) and not path.is_relative_to(estate) for path in created):
        pytest.fail(f"No new scratch catalog path under {root} outside {estate}")
