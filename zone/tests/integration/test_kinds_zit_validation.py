"""Real ZIT and validation runs honor the team's opt-in kind selection."""

import os
from pathlib import Path
import sys
from unittest.mock import patch

import pytest


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from test_land_v55_real import TeamSandbox, cl, repository_seed, sandbox

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def kinds_box(sandbox: TeamSandbox, monkeypatch: pytest.MonkeyPatch) -> TeamSandbox:
    box = sandbox
    box.env.pop("PYTEST_ADDOPTS", None)
    box.env.pop("CODETEAM_KINDS_BY_NAME", None)
    box.env.pop("CODETEAM_BUILDQ_LAUNCH", None)
    if ticket := os.environ.get("CODETEAM_BUILDQ_TICKET"):
        box.env["CODETEAM_BUILDQ_TICKET"] = ticket
    box.env.update(
        ZONE_TOOL=str(ROOT / "bin" / "zone-tool"),
        MAKEFILES=str(ROOT / "zone" / "zone.mk"),
        CODETEAM_HANG_WINDOW="600",
    )
    monkeypatch.setattr(cl, "zit_slow_tests", lambda *args: None)
    (box.repo / "Makefile").write_text(
        '.PHONY: test-one\ntest-one:\n\t@$(ZONE_TOOL) test-one "$(DIR)"\n'
    )
    box.manifest.write_text(box.manifest.read_text().replace(
        'root_files = ["README.md"]', 'root_files = ["README.md", "Makefile"]',
    ))
    return box


def _prepare(box: TeamSandbox, kind: str, enabled: bool) -> None:
    tests = box.repo / "app" / "tests"
    (tests / kind).mkdir(parents=True)
    for path, marker in (
        (tests / kind / "test_named.py", ".named-ran"),
        (tests / "test_unnamed.py", ".unnamed-ran"),
    ):
        path.write_text(
            "from pathlib import Path\n\n"
            f"def test_probe():\n    Path({marker!r}).write_text('ran')\n"
        )
    if enabled:
        with box.manifest.open("a") as manifest:
            manifest.write('\n[env]\nCODETEAM_KINDS_BY_NAME = "1"\n')


def _assert_markers(box: TeamSandbox, enabled: bool) -> None:
    assert (box.repo / ".named-ran").read_text() == "ran"
    assert (box.repo / ".unnamed-ran").exists() is not enabled


@pytest.mark.parametrize("enabled", [False, True], ids=["switch-off", "switch-on"])
def test_zit_kind_selection(kinds_box: TeamSandbox, enabled: bool) -> None:
    box = kinds_box
    _prepare(box, "integration", enabled)
    with patch.dict(os.environ, box.env, clear=True):
        assert cl.zit_passes(cl.Team(box.manifest), box.repo, "app") is True
    _assert_markers(box, enabled)


@pytest.mark.parametrize("enabled", [False, True], ids=["switch-off", "switch-on"])
def test_validation_kind_selection(
    kinds_box: TeamSandbox, monkeypatch: pytest.MonkeyPatch, enabled: bool,
) -> None:
    box = kinds_box
    _prepare(box, "validation", enabled)
    monkeypatch.chdir(box.repo)
    with patch.dict(os.environ, box.env, clear=True):
        with pytest.raises(SystemExit) as result:
            cl.cmd_validate_suite(cl.Team(box.manifest), None)
    assert result.value.code == 0
    _assert_markers(box, enabled)
