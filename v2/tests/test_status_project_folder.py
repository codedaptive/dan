from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.project_folder import project_folder


def test_project_folder_replaces_slashes_and_dots():
    assert project_folder("/Users/example/devlop/my.repo") == "-Users-example-devlop-my-repo"
    assert project_folder("relative/a.b/c") == "relative-a-b-c"
