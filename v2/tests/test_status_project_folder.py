# codechi:test zut

import pytest

from status_counts.project_folder import project_folder


@pytest.mark.parametrize("path, expected", [
    ("/home/example/devlop/my.repo", "-home-example-devlop-my-repo"),
    ("relative/a.b/c", "relative-a-b-c"),
    ("/home/ex/devlop/my_repo two", "-home-ex-devlop-my-repo-two"),
])
def test_project_folder_replaces_non_alphanumeric_characters(path, expected):
    assert project_folder(path) == expected
