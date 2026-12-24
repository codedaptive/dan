from functools import partial
from pathlib import Path

from dan.landing.main import cli
from dan.program.landing import open_landing


def land(root: Path, argv: list[str]) -> None:
    cli.main(partial(open_landing, root / "bin"), argv)
