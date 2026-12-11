import plistlib

import pytest

from codeteam_buildq_labels import buildq_labels


@pytest.mark.parametrize("queue,files,expected", [
    pytest.param("explicit", [("a", "explicit", "codeteam-buildq", "explicit")], ["explicit"], id="explicit-queue"),
    pytest.param("queue", [("a", "default", "codeteam-buildq", None)], ["default"], id="default-matches"),
    pytest.param("other", [("a", "default", "codeteam-buildq", None)], [], id="default-differs"),
    pytest.param("~/q", [("a", "home-queue", "codeteam-buildq", "~/q")], ["home-queue"], id="home-queue"),
    pytest.param("queue", [("a", "elsewhere", "codeteam-buildq", "other")], [], id="other-queue"),
    pytest.param("queue", [("a", None, None, None), ("b", "good", "codeteam-buildq", "queue")], ["good"], id="malformed-skipped"),
    pytest.param("queue", [("a", "truncated", "codeteam-buildq", "queue"), ("b", "good", "codeteam-buildq", "queue")], ["good"], id="truncated-xml-skipped"),
    pytest.param("queue", [
        ("z", "last", "codeteam-buildq", "queue"),
        ("b", "other-program", "another-program", "queue"),
        ("y", None, "codeteam-buildq", "queue"),
        ("a", "first", "codeteam-buildq", "queue"),
        ("m", "middle", "codeteam-buildq", "queue"),
    ], ["first", "middle", "last"], id="filter-and-name-order"),
])
def test_buildq_labels(tmp_path, monkeypatch, queue, files, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    root, agents = tmp_path / "root", tmp_path / "agents"
    agents.mkdir()
    for name, label, program, env_queue in files:
        path = agents / f"{name}.plist"
        if program is None:
            path.write_bytes(b"not a plist")
            continue
        plist = {"ProgramArguments": ["/usr/bin/env", str(root / "bin" / program)]}
        if label is not None:
            plist["Label"] = label
        if env_queue is not None:
            plist["EnvironmentVariables"] = {"CODETEAM_QUEUE_DIR": env_queue if env_queue.startswith("~") else str(root / "run" / env_queue)}
        data = plistlib.dumps(plist)
        if label == "truncated":
            data = data[:len(data) // 2]
        path.write_bytes(data)
    assert buildq_labels(root, tmp_path / "q" if queue == "~/q" else root / "run" / queue, agents) == expected
