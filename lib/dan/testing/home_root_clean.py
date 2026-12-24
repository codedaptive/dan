from collections.abc import Iterable
from pathlib import Path


def assert_home_root_clean(home: str | Path, set_up: Iterable[str] = ()) -> None:
    devlop = Path(home) / "devlop"
    if not devlop.is_dir():
        return
    strays = sorted(set(entry.name for entry in devlop.iterdir()) - set(set_up))
    if strays:
        raise AssertionError("home root not clean: " + ", ".join(strays))
