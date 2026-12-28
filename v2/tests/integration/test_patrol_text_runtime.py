# codechi:test zit
from types import SimpleNamespace

import pytest
from dan.scheduler import runtime_patrol

from loop_support import make_runtime

LEGACY_MANIFESTS = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


@pytest.mark.parametrize("heads,team_extra,expected,forbidden,backup,interval", [
    pytest.param({}, {}, "(here and on origin)", "GitHub", True, "", id="unset"),
    pytest.param({}, {"mirror_min": 15}, "(here and on origin)", "GitHub", True,
                 "every 15 minutes", id="mirror-15"),
    pytest.param({}, {"mirror_min": 0}, "(here and on origin)", "GitHub", True,
                 "no scheduled push", id="mirror-0"),
    pytest.param({"heads_remote": "none"}, {}, "(here)", "here and on", True, "", id="none"),
    pytest.param({"local_only": True, "heads_remote": "gh"}, {}, "(here)", "here and on", False, "", id="local-only"),
    pytest.param({"heads_remote": "https://user:tok3n@example.com/o/r.git"}, {},
                 "(here and on https://example.com/o/r.git)", "tok3n", True, "", id="url"),
    pytest.param({"mirror_remote": "none"}, {}, "(here and on origin)", "GitHub", False, "", id="mirror-none"),
    pytest.param({}, {"save_push": True}, "(here and on origin)", "GitHub", False, "", id="save-push"),
    pytest.param({"mirror_remote": ""}, {}, "(here and on origin)", "GitHub", True, "", id="mirror-blank"),
])
@pytest.mark.parametrize("manifest", [{"land": {"v55": True}}, *LEGACY_MANIFESTS])
def test_patrol_text_runtime_rides_with_backup_instructions(
        tmp_path, monkeypatch, manifest, heads, team_extra, expected, forbidden, backup, interval):
    sent = []
    rt = make_runtime(SimpleNamespace())
    rt.team = SimpleNamespace(patrol_min=30, dir=tmp_path, product="test", **{"mirror_min": 60, **team_extra},
                              data=SimpleNamespace(manifest={**manifest, **heads, "seats": {"orchestrator": "Orc-Test"}}))
    rt.store = SimpleNamespace(add=lambda *args, **kwargs: sent.append((args, kwargs)))
    rt.log = lambda *args: None
    monkeypatch.setattr(runtime_patrol, "findings", lambda *args: ["BRANCHES: 1 here"])
    monkeypatch.setattr(runtime_patrol, "record", lambda *args: ["BRANCHES: 1 here"])

    rt.patrol({}, {}, 7200)

    assert len(sent) == 1
    args, kwargs = sent[0]
    assert len(args) == 6
    assert args[:5] == ('general', 'ccdan', 'REQUEST', 'Orc-Test', 'orc')
    assert kwargs == {'ride': True}
    if backup:
        assert "refs/backup/*" in args[5]
        assert "never pushed to its branches" in args[5]
        assert "pushed to its branches" not in args[5].replace("never pushed to its branches", "")
        if interval:
            assert interval in args[5]
    else:
        assert "refs/backup/*" not in args[5]
        assert "backup mirror" not in args[5]
        assert "copied hourly" not in args[5]
    assert "get pushed" not in args[5]
    assert 'BRANCHES: 1 here' in args[5]
    assert args[5].rstrip().endswith("BRANCHES: 1 here")
    assert expected in args[5].split("BRANCHES:", 1)[1].split("Lines:", 1)[0]
    assert forbidden not in args[5]
