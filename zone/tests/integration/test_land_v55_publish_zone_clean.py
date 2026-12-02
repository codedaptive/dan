"""A real G8 publish leaves every zone folder's build output alone (SPEC-build-output-clean §2)."""
import json
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
_REAL = run_path(str(ROOT / "tests" / "integration" / "test_land_v55_real.py"))
repository_seed, pytestmark = _REAL["repository_seed"], _REAL["pytestmark"]


def test_publish_cleans_no_zone_folder(tmp_path, repository_seed):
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

    folders = [box.team / "zwt" / zone for zone in ("app", "lib")]
    for folder in folders:
        (folder / "Makefile").write_text(".PHONY: clean\nclean:\n\t@echo clean >> .clean-log\n"
                                         "clean-builds:\n\t@echo clean-builds >> .clean-log\n")
        (folder / "build-output").write_text("warm\n")
    with patch.dict("os.environ", box.env, clear=True):
        box.land("land-verdict", change, "pass")

    assert box.git("show", "main:app/a.txt").stdout == "published feature\n"
    rows = [json.loads(line) for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
    assert any(row["change_id"] == change for row in rows)
    for folder in folders:
        assert not (folder / ".clean-log").exists()
        assert (folder / "build-output").read_text() == "warm\n"
