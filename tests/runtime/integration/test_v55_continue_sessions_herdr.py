# codechi:test zit
from types import SimpleNamespace

import pytest

import dan.runtime.doors.entries.continue_sessions as entry


@pytest.mark.parametrize(
    "manifests,env_session,expected",
    [
        pytest.param(['product="a"\n[v2]\nherdr_session="alpha"'], "from-env", ["alpha"],
                     id="manifest-session"),
        pytest.param(['product="a"\n[v2]\nherdr_session="alpha"'], None, ["alpha"],
                     id="env-cleared"),
        pytest.param(['product="b"'], None, ["codeteam"], id="no-manifest-session"),
        pytest.param([
            'product="a"\n[v2]\nherdr_session="alpha"',
            'product="b"\n[v2]\nherdr_session="alpha"',
            'product="c"\n[v2]\nherdr_session="beta"',
            "invalid",
        ], None, ["alpha", "beta"], id="distinct-once"),
    ],
)
def test_continue_sessions(tmp_path, monkeypatch, manifests, env_session, expected):
    teams = tmp_path / "teams"
    teams.mkdir()
    for i, manifest in enumerate(manifests):
        (teams / f"{i}.toml").write_text(manifest)
    if env_session is None:
        monkeypatch.delenv("HERDR_SESSION", raising=False)
    else:
        monkeypatch.setenv("HERDR_SESSION", env_session)
    sessions = []
    monkeypatch.setattr(entry, "Herdr", lambda session: sessions.append(session) or
                        SimpleNamespace(agents=lambda: []))

    entry.continue_sessions(tmp_path, [])

    assert sorted(sessions) == expected
