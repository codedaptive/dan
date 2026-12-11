"""G4 runs the root zone's own ccjin checks."""
import importlib
import json
import os
from unittest.mock import patch

setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
pytestmark = setup.pytestmark


def test_root_zone_own_checks(sandbox):
    box = sandbox
    log = setup.configure(box, "root")
    box.manifest.write_text(box.manifest.read_text().replace(
        '[[lanes]]', 'orchestrator_jin_checks = { zone = ["root", "app"] }\n[[lanes]]', 1))
    for path, check in (("jin.toml", "root"), ("other/jin.toml", "other"),
                        ("app/jin.toml", "app"), ("lib/jin.toml", "lib")):
        (box.repo / path).write_text(f'[[check]]\nid = "{check}"\nlevel = "zone"\n')
    cl = setup.sets_setup.cl
    with patch.dict(os.environ, box.env, clear=True):
        team = cl.Team(str(box.manifest), create=True)
        assert cl.ccjin_zit(team, box.repo, "orc") == 0
    assert [json.loads(line)["argv"] for line in log.read_text().splitlines()] == [["status", "root", "app", "--json"], ["run", "root", "app"]]
