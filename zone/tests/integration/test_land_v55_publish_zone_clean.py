"""A real G8 publish cleans idle zone folders without holding up publication."""
import contextlib
import json
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
_REAL = run_path(str(ROOT / "tests" / "integration" / "test_land_v55_real.py"))
repository_seed, pytestmark = _REAL["repository_seed"], _REAL["pytestmark"]


@pytest.mark.parametrize("case", ["both", "clean-only", "locked", "open-request", "clean-fails", "builds-only"])
def test_publish_cleans_idle_zones(tmp_path, repository_seed, case):
    box = _REAL["TeamSandbox"](tmp_path, repository_seed)
    box.env["CODETEAM_MANIFEST"] = str(box.manifest)
    box.land("wo-cut", "lib", "lib-bootstrap")
    box.land("folder-remove", "lib-bootstrap")
    tree = box.cut("feature")
    (tree / "app/a.txt").write_text("published feature\n")
    box.jj("commit", "-m", "feature", cwd=tree)
    box.land("join", "feature")
    _, change, commit = box.land("squash", "app", "-m", "feature").stdout.split()
    box.land("approve", change, commit)
    box.land("land-change", change)
    if case == "open-request":
        assert box.cut("still-open").is_dir()

    app, lib = (box.team / "zwt" / zone for zone in ("app", "lib"))
    for folder in (app, lib):
        clean = "@false" if folder == app and case == "clean-fails" else "@echo clean >> .clean-log"
        builds = "" if folder == app and case == "clean-only" else "clean-builds:\n\t@echo clean-builds >> .clean-log\n"
        rule = "" if folder == app and case == "builds-only" else f".PHONY: clean\nclean:\n\t{clean}\n"
        (folder / "Makefile").write_text(f"{rule}{builds}")
    lock = _REAL["cl"].codeteam_jj.zit_lock(box.repo, "zone/app") if case == "locked" else contextlib.nullcontext()
    with patch.dict("os.environ", box.env, clear=True), lock:
        result = box.land("land-verdict", change, "pass")

    assert box.git("show", "main:app/a.txt").stdout == "published feature\n"
    rows = [json.loads(line) for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
    assert any(row["change_id"] == change for row in rows)
    assert (lib / ".clean-log").is_file()
    assert (lib / ".clean-log").read_text().splitlines() == ["clean", "clean-builds"]
    if case in ("locked", "open-request", "clean-fails", "builds-only"):
        assert not (app / ".clean-log").exists()
    else:
        expected = ["clean"] if case == "clean-only" else ["clean", "clean-builds"]
        assert (app / ".clean-log").read_text().splitlines() == expected
    if case == "clean-only":
        assert "clean-builds" not in result.stdout + result.stderr
    if case == "clean-fails":
        assert len([line for line in result.stderr.splitlines() if str(app) in line and "clean" in line]) == 1
