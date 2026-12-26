from collections import UserDict
from pathlib import Path

from dan.fakes.anchor import anchor
from dan.model.files import FilePath


class AnchoredLinks(UserDict[Path, str | Path]):
    def __setitem__(self, path: FilePath, target: str | Path) -> None:
        super().__setitem__(anchor(path), target)

    def __getitem__(self, path: FilePath) -> str | Path:
        return super().__getitem__(anchor(path))

    def __contains__(self, path: FilePath) -> bool:
        return super().__contains__(anchor(path))

    def __delitem__(self, path: FilePath) -> None:
        super().__delitem__(anchor(path))
