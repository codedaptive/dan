# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.api_resume.zone_copies import zone_copies


@pytest.mark.parametrize("land,log,remote,expected,calls", [
    pytest.param({}, None, [], ([], "zone copies on GitHub not checked: [land] zone_remote is not set in the manifest"), [], id="unset-remote"),
    pytest.param({"zone_remote": ""}, None, [], ([], "zone copies on GitHub not checked: [land] zone_remote is not set in the manifest"), [], id="empty-remote"),
    pytest.param({"zone_remote": "upstream"}, None, [], ([], ""), [], id="no-log"),
    pytest.param({"zone_remote": "upstream"}, 'broken\n[]\n{"zone":"cli"}\n', [], ([], ""), [], id="no-valid-rows"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"a"}\n',
        ["a\trefs/heads/zone/2.x/cli"], ([], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="match"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"a"}\n',
        ["b\trefs/heads/zone/2.x/cli"], (["zone/2.x/cli"], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="different-sha"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"a"}\n',
        [], (["zone/2.x/cli"], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="missing-ref"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"cli","ref":"refs/heads/zone/2.x/old","sha":"a"}\n'
        '{"landed":"w2","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"b"}\n',
        ["b refs/heads/zone/2.x/cli"], ([], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="last-row-wins"),
    pytest.param({"zone_remote": "upstream"},
        'broken\n[]\n{"zone":"bad"}\n'
        '{"landed":1,"zone":"cli","ref":"refs/heads/ignored","sha":"a"}\n'
        '{"landed":"w","zone":1,"ref":"refs/heads/ignored","sha":"a"}\n'
        '{"landed":"w","zone":"cli","ref":1,"sha":"a"}\n'
        '{"landed":"w","zone":"cli","ref":"refs/heads/ignored","sha":1}\n'
        '{"landed":"w2","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"b"}\n'
        '{"landed":"bad","zone":"cli","ref":"refs/heads/ignored"}\n',
        ["b refs/heads/zone/2.x/cli"], ([], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli")], id="skip-bad-rows"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"cli","ref":"refs/heads/zone-replay/2.x/cli/base","sha":"a"}\n',
        ["b refs/heads/zone-replay/2.x/cli/base"], (["zone-replay/2.x/cli/base"], ""),
        [("ls-remote", "upstream", "refs/heads/zone-replay/2.x/cli/base")], id="replay-ref"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"runtime","ref":"refs/heads/zone/2.x/runtime","sha":"a"}\n'
        '{"landed":"w2","zone":"cli","ref":"refs/heads/zone-replay/2.x/cli/base","sha":"b"}\n'
        '{"landed":"w3","zone":"other","ref":"refs/heads/zone/2.x/runtime","sha":"a"}\n',
        ["a refs/heads/zone/2.x/runtime", "b refs/heads/zone-replay/2.x/cli/base"], ([], ""),
        [("ls-remote", "upstream", "refs/heads/zone-replay/2.x/cli/base", "refs/heads/zone/2.x/runtime")], id="sorted-distinct-refs"),
    pytest.param({"zone_remote": "upstream"},
        '{"landed":"w1","zone":"runtime","ref":"refs/heads/zone/2.x/runtime","sha":"a"}\n'
        '{"landed":"w2","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"b"}\n',
        [], (["zone/2.x/cli", "zone/2.x/runtime"], ""),
        [("ls-remote", "upstream", "refs/heads/zone/2.x/cli", "refs/heads/zone/2.x/runtime")], id="sorted-unmirrored"),
])
def test_zone_copies(runtime_session, tmp_path, land, log, remote, expected, calls):
    if log is not None:
        runtime_session.ports.files.ensure_folder(tmp_path / "land")
        runtime_session.ports.files.write_text(tmp_path / "land" / "landed.log", log)
    seen = []

    def lines(*args):
        seen.append(args)
        return remote

    t = SimpleNamespace(m={"land": land}, root=tmp_path)
    assert zone_copies(runtime_session, t, lines) == expected
    assert seen == calls
