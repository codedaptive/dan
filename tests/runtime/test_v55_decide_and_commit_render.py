from types import SimpleNamespace

import pytest
from dan.runtime.approvals import Approvals
from dan.runtime.roles_landing import history_words


@pytest.mark.parametrize("manifest", [{}, {"land": {"history": "ccwuji"}}])
def test_decide_and_save(manifest):
    words = history_words(SimpleNamespace(m=manifest))
    text = " ".join(words.values())
    assert 'ccwuji save "<sentence> Chose: <what and why>"' in text
    assert "jj " not in text
    assert "Only what no document settles goes further" not in text


@pytest.mark.parametrize("lane, selector", [
    ({"path": "lib/app"}, "--level unit lib/app"),
    ({"jin_checks": {"unit": ["first", "second"]}}, "first second"),
])
def test_role_checks_use_ids_or_folder(team, lane, selector):
    team.m = {"land": {"root_files": ["jin.toml"]}}
    values = Approvals.ccjin_values(team, lane, "ccjin")
    assert f"ccjin run {selector}" in values["ccjin_tests"]
    assert f"ccjin status {selector}" in values["join_rerun"]
    assert f"ccjin run {selector}" in values["join_rerun"]
    assert "ccjin status" in values["g2_review"]
    assert "{{" not in "".join(values.values())


@pytest.mark.parametrize("lane", [
    {"path": "lib/app"},
    {"path": ".", "owns": ["lib/app"], "jin_checks": {"unit": ["app-unit"]}},
    {"path": "lib/app", "jin_checks": {"unit": ["app-unit"]}},
])
@pytest.mark.parametrize("roots", [[], ["jin.toml"]])
def test_jin2_role_proves_without_selectors(team, lane, roots):
    team.m = {"land": {"jin": 2, "root_files": roots}}
    values = Approvals.ccjin_values(team, lane, "ccjin")
    assert "a request's checks" in values["ccjin_tests"]
    for field in ("ccjin_tests", "g1_tests", "join_rerun"):
        assert "`ccjin prove`" in values[field] and "until it no longer exits 5" in values[field]
    assert "`ccjin prove --plan`" in values["join_rerun"]
    for field in ("g2_review", "lead_review"):
        assert "`ccjin prove --plan` and `ccjin show`" in values[field]
        assert "nothing" in values[field] and "`ccjin prove`" not in values[field]
    assert values["lead_ccjin"] == ", `ccjin prove`, `ccjin show`"
    text = "".join(values.values())
    for verb in ("run", "status", "checks", "learn", "reproduce", "clean"):
        assert f"ccjin {verb}" not in text
    for token in ("unit checks", "app-unit", "lib/app", "--level", "--fresh", "--failed", "--only", "--reach", "{{"):
        assert token not in text


@pytest.mark.parametrize("land", [{}, {"jin": "2"}])
def test_without_jin_keeps_default_role(team, land):
    team.m = {"land": land}
    assert Approvals.ccjin_values(team, {"path": "lib/app"}, "ccjin") == {}
