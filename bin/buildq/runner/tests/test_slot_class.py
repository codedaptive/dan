import pytest


@pytest.mark.parametrize(
    "env, expected",
    [
        pytest.param({"CODETEAM_LANDING": "1"}, "land", id="landing"),
        pytest.param({"CODETEAM_LANDING": "1", "CODETEAM_TEST_GROUP": "validation"}, "full", id="validation"),
        pytest.param({"CODETEAM_SLOT_CLASS": "pre"}, "pre", id="override"),
        pytest.param({"CODETEAM_SLOT_CLASS": "post", "CODETEAM_LANDING": "1"}, "post", id="override-landing"),
        pytest.param({}, "dev", id="plain"),
    ],
)
def test_slot_class(slot, monkeypatch, env, expected):
    for name in ("CODETEAM_SLOT_CLASS", "CODETEAM_LANDING", "CODETEAM_TEST_GROUP"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert slot.slot_class() == expected
