"""Real role templates joined to common_values: actionable fields, not English sentences."""
import os

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only (D478); run with CODETEAM_TEST_GROUP=integration")


@pytest.mark.parametrize("lab,branches,extra,absent", [
    (True, ("`main`",), "codeteam-land example.toml validate-run", ("Stage 7", "`integration`", "`landing`", "migrate-v54")),
    (False, ("`main`", "`integration`", "`landing`"), "codeteam-land example.toml migrate-v54", ()),
])
def test_landing_promotion_action_fields(lab, branches, extra, absent, lab_roles):
    text = lab_roles.cl.landing_promotion(lab_roles.team(lab))
    assert all(branch in text for branch in branches)
    assert extra in text and all(token not in text for token in absent)
    assert "codeteam-land example.toml wo-cut orc <name>" in text
    assert "codeteam-land example.toml land <name>" in text
    if not lab:
        assert "Stage 7" in text


@pytest.mark.parametrize("lab,branch,phase", [(True, "`main`", "Stage 4"), (False, "landing", "Stage 7")])
def test_orchestrator_bullets_action_fields(lab, branch, phase, lab_roles):
    text = lab_roles.cl.land_orc_bullets(lab_roles.team(lab))
    assert branch in text and phase in text
    if lab:
        assert "codeteam-land example.toml wo-pull <wo>" in text and "Stage 7" not in text


@pytest.mark.parametrize("lab,branch", [(True, "`main`"), (False, "`integration`")])
def test_lane_folder_paths_and_branch(lab, branch, lab_roles):
    text = lab_roles.cl.folders_section(lab_roles.team(lab), {"lanes": {"alpha": {}}}, "alpha")
    assert all(token in text for token in (branch, "team/wo/alpha", "ledgers/alpha/reports/archive"))


def test_v55_role_renders_command_tokens_without_unresolved_fields(lab_roles):
    text = lab_roles.render(False, "zone-v55.md", v55=True)
    assert "{{" not in text and "}}" not in text
    assert "spec-guard-check" in text and "doc-fix" in text
