"""A seeded integration folder supplies G7's called-by lines."""
import importlib
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)


def test_seeded_folder_answers_landing_blast(monkeypatch, tmp_path):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_v55_ccting_seed_blast")
    stand_in = tmp_path / "ccting-stand-in"
    stand_in.write_text('''#!/bin/sh
if [ "$1" = init ]; then
    mkdir -p "$2/.codegraph"
    touch "$2/.codegraph/tessera.db"
    exit 0
fi
if [ "$1" = blast ]; then
    while [ "$1" != -p ]; do shift; done
    [ -f "$2/.codegraph/tessera.db" ] || exit 1
    printf '%s\\n' '{"seeds":[{"name":"view","path":"web/view.py","span":"L3-L9"}],"impacted":[{"name":"render","path":"app/a.py","span":"L12-L20"}]}'
    exit 0
fi
exit 1
''')
    stand_in.chmod(0o755)
    monkeypatch.setenv("CODETEAM_CCTING", str(stand_in))
    monkeypatch.setattr(cl, "CCTING", os.environ["CODETEAM_CCTING"], raising=False)
    here = tmp_path / "bin"
    here.mkdir()
    monkeypatch.setattr(cl, "HERE", here)
    folder = tmp_path / "folder"
    folder.mkdir()
    team = SimpleNamespace(c=lambda key, default: default)

    cl.seed_folder(team, folder, wait=True)
    assert (folder / ".codegraph" / "tessera.db").is_file()
    assert cl.landing_blast(team, folder, "base") == ("ccting", (
        ["  view (web/view.py:L3-L9)", "    called by render (app/a.py:12)"], ["app/a.py"]))
