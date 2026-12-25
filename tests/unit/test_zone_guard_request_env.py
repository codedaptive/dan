# codechi:test zut
import dan.testing.request as request


def test_request_env_uses_env_name(monkeypatch):
    monkeypatch.setattr(request, "env_name", lambda key: "X_" + key)
    env = request.Request().env
    assert "X_CODETEAM_MANIFEST" in env
    assert "CODETEAM_MANIFEST" not in env
