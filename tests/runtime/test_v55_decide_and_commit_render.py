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
def test_role_checks_use_ids_or_folder(lane, selector):
    values = Approvals.ccjin_values(lane, "ccjin")
    assert f"ccjin run {selector}" in values["ccjin_tests"]
    assert f"ccjin status {selector}" in values["join_rerun"]
    assert f"ccjin run {selector}" in values["join_rerun"]
    assert "ccjin status" in values["g2_review"]
    assert "{{" not in "".join(values.values())
