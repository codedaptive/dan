import re
from pathlib import Path

import pytest


def stores_proof(observer: Path, lines: list[str], *, required: bool) -> None:
    found = False
    for line in lines:
        for name in re.findall(r"\bstore:\s*([^,)\n]*)", line):
            path = Path(name.strip())
            if path != observer or path.resolve() != observer:
                pytest.fail(f"Expected scratch observer store {observer}, got {name}")
            found = True
    if required and not found:
        pytest.fail("Scratch moot logged no observer store line")
