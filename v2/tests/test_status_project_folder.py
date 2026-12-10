from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.project_folder import project_folder


@pytest.mark.parametrize("path, expected", [
    ("/Users/example/devlop/my.repo", "-Users-example-devlop-my-repo"),
    ("relative/a.b/c", "relative-a-b-c"),
    ("/Users/ex/devlop/my_repo two", "-Users-ex-devlop-my-repo-two"),
])
def test_project_folder_replaces_non_alphanumeric_characters(path, expected):
    assert project_folder(path) == expected
