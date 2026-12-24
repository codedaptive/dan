from pathlib import Path

import pytest


def planned_estate(root: Path, location: Path, estates: dict[str, Path], name: str) -> Path:
    if name in estates:
        pytest.fail(f"Scratch catalog unexpectedly contains {name} before registration")
    estate = (location / name).resolve()
    if not estate.is_relative_to(root.resolve()):
        pytest.fail(f"Refusing to register estate outside {root}: {estate}")
    return estate
