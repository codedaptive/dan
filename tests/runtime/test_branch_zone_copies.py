# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.api_resume.zone_copies import zone_copies


@pytest.mark.parametrize("land,checkpoints,remote,expected,calls", [
    pytest.param({}, [], [], ([], "zone copies on GitHub not checked: [land] zone_remote is not set in the manifest"), [], id="unset-remote"),
    pytest.param({"zone_remote": ""}, [], [], ([], "zone copies on GitHub not checked: [land] zone_remote is not set in the manifest"), [], id="empty-remote"),
    pytest.param({"zone_remote": "upstream"}, [], [], ([], ""), [], id="no-checkpoints"),
    pytest.param({"zone_remote": "upstream"}, [("refs/heads/zone/2.x/cli", "a")],
        ["a\trefs/heads/zone/2.x/cli"], ([], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="match"),
    pytest.param({"zone_remote": "upstream"}, [("refs/heads/zone/2.x/cli", "a")],
        ["b\trefs/heads/zone/2.x/cli"], (["zone/2.x/cli"], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="different-sha"),
    pytest.param({"zone_remote": "upstream"}, [("refs/heads/zone/2.x/cli", "a")],
        [], (["zone/2.x/cli"], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="missing-ref"),
    pytest.param({"zone_remote": "upstream"}, [("refs/heads/zone-replay/2.x/cli/base", "a")],
        ["b refs/heads/zone-replay/2.x/cli/base"], (["zone-replay/2.x/cli/base"], ""),
        [("ls-remote", "upstream", "refs/heads/zone-replay/2.x/cli/base")], id="replay-ref"),
    pytest.param({"zone_remote": "upstream"}, [("refs/heads/zone/2.x/runtime", "a"), ("refs/heads/zone-replay/2.x/cli/base", "b"), ("refs/heads/zone/2.x/runtime", "a")],
        ["a refs/heads/zone/2.x/runtime", "b refs/heads/zone-replay/2.x/cli/base"], ([], ""),
        [("ls-remote", "upstream", "refs/heads/zone-replay/2.x/cli/base", "refs/heads/zone/2.x/runtime")], id="sorted-distinct-refs"),
    pytest.param({"zone_remote": "upstream"}, [("refs/heads/zone/2.x/runtime", "a"), ("refs/heads/zone/2.x/cli", "b")],
        [], (["zone/2.x/cli", "zone/2.x/runtime"], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli", "refs/heads/zone/2.x/runtime")], id="sorted-unmirrored"),
])
def test_zone_copies(runtime_session, tmp_path, monkeypatch, land, checkpoints, remote, expected, calls):
    read = []

    def stand_in(files, folder):
        read.append((files, folder))
        return checkpoints

    monkeypatch.setattr("dan.runtime.api_resume.zone_copies.landed_checkpoints", stand_in)
    seen = []

    def lines(*args):
        seen.append(args)
        return remote

    t = SimpleNamespace(m={"land": land}, root=tmp_path)
    assert zone_copies(runtime_session, t, lines) == expected
    assert seen == calls
    if land.get("zone_remote"):
        [(files, folder)] = read
        assert files is runtime_session.ports.files
        assert folder == tmp_path / "land"
    else:
        assert read == []
