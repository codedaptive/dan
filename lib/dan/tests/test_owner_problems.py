# codechi:test zut
import pytest

from dan.paths.owner_problems import owner_problems


@pytest.mark.parametrize(
    ("manifest", "files", "expected"),
    [
        pytest.param({}, ["unowned.txt"], [("unowned.txt", ())], id="unowned"),
        pytest.param(
            {"lanes": [{"name": "b", "path": "src", "owns": []},
                       {"name": "a", "path": "other", "owns": ["src/*.py"]}]},
            ["src/app.py"], [("src/app.py", ("b", "a"))], id="two-lanes",
        ),
        pytest.param(
            {"orchestrator_owns": ["docs"]}, ["docs/readme.md"], [], id="orchestrator-only",
        ),
        pytest.param(
            {"orchestrator_owns": ["src"],
             "lanes": [{"name": "lane", "path": "src", "owns": []}]},
            ["src/app.py"], [("src/app.py", ("orchestrator", "lane"))],
            id="orchestrator-and-lane",
        ),
        pytest.param(
            {"lanes": [{"name": "lane", "path": "src", "owns": []}]},
            ["src/app.py"], [], id="one-lane",
        ),
        pytest.param(
            {}, ["z.txt", "a.txt", "m.txt"],
            [("a.txt", ()), ("m.txt", ()), ("z.txt", ())], id="sorted-output",
        ),
    ],
)
def test_owner_problems(manifest, files, expected):
    assert owner_problems(manifest, files) == expected
