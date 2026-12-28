from pathlib import Path

from dan.model.files import FilePath
from dan.paths.expand_home_or_literal import expand_home_or_literal
from dan.ports.deck import DeckPorts


def expand_user(ports: DeckPorts, path: FilePath) -> Path:
    def named_user(user: str) -> str | None:
        name = "~" + user
        expanded = ports.files.expanduser(name)
        return None if expanded == name else expanded

    return Path(expand_home_or_literal(str(path), str(ports.home), named_user))
