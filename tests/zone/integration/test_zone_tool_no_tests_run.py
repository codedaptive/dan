"""A command-line Make group reaches the pytest collection hook."""
import json
import sys


def test_integration_group_reaches_pytest(cli_repo, root):
    command = ["make", "--no-print-directory", "test-one", "DIR=pkg", "GROUP=integration"]
    repo, env, tool, _ = cli_repo
    env.update(ZONE_PYTHON=sys.executable, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"))
    (repo / "pkg/integration").mkdir(parents=True)
    (repo / "pkg/conftest.py").write_text(
        "import os\nimport pytest\n"
        "def pytest_collection_modifyitems(items):\n"
        "    if os.environ.get('CODETEAM_TEST_GROUP', 'unit') != 'integration':\n"
        "        for item in items:\n"
        "            if item.path.parent.name == 'integration':\n"
        "                item.add_marker(pytest.mark.skip(reason='integration only'))\n"
    )
    (repo / "pkg/integration/test_i.py").write_text("def test_i(): pass\n")
    run = tool("test", "--key", "k", "--", *command)
    assert run.returncode == 0, run.stdout + run.stderr
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert (record["result"], record["exit"]) == ("PASS", 0)
