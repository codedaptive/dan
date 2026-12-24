# codechi:test zit
import pytest
from dan.paths.env_name import env_name
from dan.paths.queue import queue_path
from dan.buildq.slot.admission import slot_class


@pytest.mark.parametrize("value, expected", [("~/q", "home"), (None, "default")], ids=["home", "default"])
def test_queue_dir(ports, tmp_path, monkeypatch, value, expected):
    monkeypatch.setitem(ports.env, "HOME", str(tmp_path))
    if value is None:
        monkeypatch.delitem(ports.env, "CODETEAM_QUEUE_DIR", raising=False)
    else:
        monkeypatch.setitem(ports.env, "CODETEAM_QUEUE_DIR", value)
    assert queue_path(ports.env, ports.expand, lambda: ports.root) == (tmp_path / "q" if expected == "home" else ports.root / "run" / "queue")


@pytest.mark.parametrize(
    "env, expected",
    [
        pytest.param({env_name("CODETEAM_LANDING"): "1"}, "land", id="landing"),
        pytest.param({env_name("CODETEAM_LANDING"): "1", env_name("CODETEAM_TEST_GROUP"): "validation"}, "full", id="validation"),
        pytest.param({env_name("CODETEAM_SLOT_CLASS"): "pre"}, "pre", id="override"),
        pytest.param({env_name("CODETEAM_SLOT_CLASS"): "post", env_name("CODETEAM_LANDING"): "1"}, "post", id="override-landing"),
        pytest.param({}, "dev", id="plain"),
    ],
)
def test_slot_class(ports, monkeypatch, env, expected):
    for name in (env_name("CODETEAM_SLOT_CLASS"), env_name("CODETEAM_LANDING"), env_name("CODETEAM_TEST_GROUP")):
        monkeypatch.delitem(ports.env, name, raising=False)
    for name, value in env.items():
        monkeypatch.setitem(ports.env, name, value)
    assert slot_class(ports) == expected
