from pathlib import Path

import pytest

from dan.fakes.git import FakeGit
from dan.landing.landing.kit_crates import kit_crates
from landing_cases import memory


@pytest.mark.parametrize(
    ("root", "expected"),
    [
        pytest.param(".", ["python"], id="repository-root"),
        pytest.param("kit", ["kit/python"], id="named-root"),
    ],
)
def test_kit_crates(root, expected):
    ports = memory()
    tree = Path("/tree")
    kit = tree / root
    ports.files.ensure_folder(kit / "python")
    ports.files.ensure_folder(kit / "notes")
    ports.files.write_text(kit / "pyproject.toml", "")
    ports.files.write_text(kit / "python" / "pyproject.toml", "")
    ports.git_index = FakeGit(ports.clock)
    ports.git_index.init(str(tree))
    ports.git_index.working(str(tree)).files[str(Path(root) / "python" / "pyproject.toml")] = b""
    ports.git_index.stage(str(tree))
    assert kit_crates(ports, tree, root) == expected
