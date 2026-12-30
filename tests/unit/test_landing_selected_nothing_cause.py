# codechi:test zut
import pytest

from dan.landing.checks.g7_no_step import g7_no_step
from dan.landing.checks.selected_nothing_cause import selected_nothing_cause


@pytest.mark.parametrize(
    "test_file,content,expected",
    [
        pytest.param("app/tests/integration/test_selection.py",
                     "from dan.integration.rit_roots import rit_roots\nvalue = 'rit_case'\n",
                     None, id="import-and-string"),
        pytest.param("app/tests/integration/test_queue.py", "roots = ports.rit_roots\n",
                     None, id="attribute"),
        pytest.param("app/tests/integration/test_python.py", "def rit_x(): pass\n",
                     "app/tests/integration/test_python.py", id="python-definition"),
        pytest.param("app/tests/integration/test_rust.rs", "fn rit_x() {}\n",
                     "app/tests/integration/test_rust.rs", id="rust-definition"),
    ],
)
def test_selected_nothing_cause(landing_case, test_file, content, expected):
    ports, team = landing_case
    team.zones = {"app": ["app"]}
    ports.tree_files = lambda team, folder: [test_file]
    path = team.repo / test_file
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, content)

    cause = selected_nothing_cause(ports, team, team.repo, "app", "rit_")

    if expected is None:
        assert cause is None
    else:
        assert cause == f"holds RIT file {expected} and selects no zone check; the zone needs a zone check for its tests"


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("from dan.integration.rit_roots import rit_roots\nvalue = 'rit_case'\n", id="import-and-string"),
        pytest.param("roots = ports.rit_roots\n", id="attribute"),
    ],
)
def test_g7_no_step_ignores_mention_only_files(landing_case, content):
    ports, team = landing_case
    team.m = {"land": {"jin": 0, "rit_selector": "rit_"}}
    team.zones = {"app": ["app"]}
    test_file = "app/tests/integration/test_app.py"
    ports.tree_files = lambda team, folder: [test_file]
    path = team.repo / test_file
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, content)

    assert g7_no_step(ports, team, team.repo, ["app"], ["other/src/code.py"], [], lambda zone: []) == []
