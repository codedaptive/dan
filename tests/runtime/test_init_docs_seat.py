# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.init.provision import add_docs_seat


@pytest.mark.parametrize(
    "manifest_bytes",
    [
        pytest.param(b"seats = [\n", id="invalid-toml"),
        pytest.param(b'seats = "x"\n', id="seats-string"),
        pytest.param(b"seats = 1\n", id="seats-integer"),
        pytest.param(b"seats = [1]\n", id="seats-array"),
    ],
)
def test_add_docs_seat_refuses_bad_manifest(runtime_session, shared_files, tmp_path, capsys, manifest_bytes):
    manifest = tmp_path / "t.toml"
    shared_files.write(manifest, manifest_bytes)
    team = SimpleNamespace(manifest=manifest, m={"land": {"enabled": True}, "seats": {}}, assistants={})

    add_docs_seat(runtime_session.ports, team, True)

    assert shared_files.read_bytes(manifest) == manifest_bytes
    assert team.assistants == {}
    assert capsys.readouterr() == ("", "")
