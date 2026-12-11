import pytest


@pytest.mark.parametrize("value, expected", [("~/q", "home"), (None, "default")], ids=["home", "default"])
def test_queue_dir(slot, tmp_path, monkeypatch, value, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    if value is None:
        monkeypatch.delenv("CODETEAM_QUEUE_DIR", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_QUEUE_DIR", value)
    assert slot.queue_dir() == (tmp_path / "q" if expected == "home" else slot.HERE.parent / "run" / "queue")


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
