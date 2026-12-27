# codechi:test zit
from types import SimpleNamespace

import pytest
from dan.runtime.approvals import Approvals
from dan.runtime.roles_landing import history_words


@pytest.mark.parametrize("manifest,switched", [
    pytest.param({}, False, id="unswitched-empty"),
    pytest.param({"land": {"history": "ccwuji"}}, False, id="unswitched-ccwuji-history"),
    pytest.param({"v2": {"save_push": True}, "heads_remote": "none"}, False, id="unswitched-no-remote"),
    pytest.param({"v2": {"save_push": True}, "heads_remote": "./backup"}, False, id="unswitched-local-remote"),
    pytest.param({"v2": {"save_push": True}}, True, id="switched"),
    pytest.param({"land": {"history": "ccwuji"}, "v2": {"save_push": True}}, True,
                 id="switched-ccwuji-history"),
])
def test_decide_and_save(runtime_session, tmp_path, manifest, switched):
    git = runtime_session.ports.git
    git.init(str(tmp_path))
    if switched:
        git.set_config(str(tmp_path), "remote.origin.url", "https://host/o/r.git")
    words = history_words(git, SimpleNamespace(m=manifest, repo=tmp_path))
    assert "save-push" not in words["vcs_rule"]
    if switched:
        assert '`ccwuji save-push "<sentence>"`' in words["vcs_rule_zone"]
        assert "tool-check" in words["vcs_rule_zone"]
        assert '`ccwuji save-push "<sentence>"`' in words["lead_verbs"]
        assert "hand-back" in words["lead_verbs"]
        assert '`ccwuji save "<sentence> Chose: <what and why>"`' not in words["lead_verbs"]
    else:
        assert all("save-push" not in value for value in words.values())
        assert '`ccwuji save "<sentence>"`' in words["lead_verbs"]
        assert '`ccwuji save "<sentence> Chose: <what and why>"`' in words["lead_verbs"]
    text = " ".join(words.values())
    if switched:
        assert '`ccwuji save-push "<sentence> Chose: <what and why>"`' in words["lead_verbs"]
    assert '`ccwuji save "<sentence> Chose: <what and why>"`' in words["vcs_rule_zone"]
    assert 'save-push "<sentence> Chose' not in words["vcs_rule_zone"]
    assert "jj " not in text
    assert "Only what no document settles goes further" not in text


@pytest.mark.parametrize("lane", [
    {"path": "lib/app"},
    {"path": ".", "owns": ["lib/app"]},
    {"path": "lib/app"},
], ids=["lib-app", "root-owns-lib-app", "lib-app-repeat"])
@pytest.mark.parametrize("roots", [[], ["jin.toml"]], ids=["empty", "jin-toml"])
def test_jin2_role_proves_without_selectors(team, lane, roots):
    team.m = {"land": {"jin": 2, "root_files": roots}}
    values = Approvals.ccjin_values(team, lane, "ccjin")
    assert "a request's checks" in values["ccjin_tests"]
    for field in ("ccjin_tests", "g1_tests", "join_rerun"):
        assert "`ccjin prove --level zut`" in values[field] and "until it no longer exits 5" in values[field]
    assert "`ccjin prove --level zut --plan`" in values["join_rerun"]
    for field in ("g2_review", "lead_review"):
        assert "`ccjin prove --level zut --plan` and `ccjin show`" in values[field]
        assert "nothing" in values[field] and "`ccjin prove --level zut`" not in values[field]
    assert values["lead_ccjin"] == ", `ccjin prove --level zut`, `ccjin show`"
    text = "".join(values.values())
    assert "ccjin prove --level zit" in text and "ccjin prove --level rit" in text
    for verb in ("run", "status", "checks", "learn", "reproduce", "clean"):
        assert f"jin {verb}" not in text
    for token in ("unit checks", "app-unit", "lib/app", "--fresh", "--failed", "--only", "--reach", "{{"):
        assert token not in text


@pytest.mark.parametrize("land", [{}, {"jin": "2"}, {"jin": 0}], ids=["empty", "jin-str-2", "jin-0"])
def test_without_jin_keeps_default_role(team, land):
    team.m = {"land": land}
    assert Approvals.ccjin_values(team, {"path": "lib/app"}, "ccjin") == {}
