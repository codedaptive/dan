"""bin/land_v55/jj_withdraw.py against real jj and Git.

These drive the real jj binary in the sandbox of test_codeteam_jj_real.py (a real colocated repo, a bare remote and sparse
workspaces) as landing-tool integration tests (rule 11, S-32). The sandbox, its fixtures and _record are loaded from
zone/tests/integration/test_codeteam_jj_real.py, not copied; only the helpers are taken from it, so its own tests are
not collected here.
"""

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

_REAL = Path(__file__).resolve().parents[3] / "zone" / "tests" / "integration" / "test_codeteam_jj_real.py"
_SPEC = importlib.util.spec_from_file_location("codeteam_jj_real_helpers", _REAL)
_real = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_real)
jj_folders = _real.jj_folders
_record = _real._record
sandbox = _real.sandbox
zone_only = _real.zone_only

_WITHDRAW = Path(__file__).resolve().parents[3] / "bin" / "land_v55" / "jj_withdraw.py"
_WITHDRAW_SPEC = importlib.util.spec_from_file_location("land_v55.jj_withdraw", _WITHDRAW)
_withdraw = importlib.util.module_from_spec(_WITHDRAW_SPEC)
_withdraw.host = SimpleNamespace(codeteam_jj=jj_folders)
_WITHDRAW_SPEC.loader.exec_module(_withdraw)

ZONE = "zone-test"
RECORD = ".jj/codeteam-squash-zone-test"


def _squash(box, zone):
    (zone / "zone/src/widget.py").write_text("VALUE = 'squashed'\n")
    _record(box, zone, ZONE, "zone work under review")
    made = jj_folders.squash(box.repo, zone, "main", ZONE, "squash under review", config=box.config)
    assert (box.repo / RECORD).read_text() == made.change_id + "\n"
    return made


def test_withdraw_refuses_while_a_request_folder_is_open_on_the_squash(zone_only):
    box, zone = zone_only
    made = _squash(box, zone)
    request = box.root / "request-folder"
    jj_folders.add_request_folder(box.repo, zone, request, "request-folder", ZONE, ["zone"], config=box.config)
    tip = box.commit_id(ZONE, cwd=zone)
    working = box.commit_id(cwd=zone)

    with pytest.raises(jj_folders.FoldersOpen) as raised:
        _withdraw.jj_withdraw(box.repo, zone, "main", ZONE, config=box.config)

    assert raised.value.folders == ("request-folder",)
    assert tip == made.commit_id
    assert box.commit_id(ZONE, cwd=zone) == made.commit_id
    assert box.commit_id(cwd=zone) == working
    assert box.commit_id(made.change_id, cwd=zone) == made.commit_id
    assert (box.repo / RECORD).read_text() == made.change_id + "\n"


def test_withdraw_refuses_a_published_squash_and_moves_nothing(zone_only):
    box, zone = zone_only
    made = _squash(box, zone)
    # Being an ancestor of origin is published, as squash_out's own real test shows.
    box.jj("new", made.change_id)
    (box.repo / "other/hidden.txt").write_text("published past the squash\n")
    _record(box, box.repo, "main", "main includes the squash")
    origin = box.git("rev-parse", "main")
    tip = box.commit_id(ZONE, cwd=zone)
    working = box.commit_id(cwd=zone)

    with pytest.raises(jj_folders.JjError, match="no squash out to withdraw"):
        _withdraw.jj_withdraw(box.repo, zone, "main", ZONE, config=box.config)

    assert box.git("rev-parse", "main") == origin
    assert tip == made.commit_id
    assert box.commit_id(ZONE, cwd=zone) == made.commit_id
    assert box.commit_id(cwd=zone) == working
    assert (box.repo / RECORD).read_text() == made.change_id + "\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
