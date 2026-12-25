# codechi:test zit
import json

import pytest

from dan.model.model_refused import ModelRefused


ROUTING = {
    "families": ["gpt", "agy"],
    "agy_roles": ["request-lead-neon", "port-coder-neon", "security-reviewer"],
    "agy_role_model": "gemini-4-neon-high",
    "fallback_families": ["gpt"],
}
BAD = ["neon", "helium", "gemini-pro-orchestrator-neon", "unknown", "gpt-6.2-sol", "gpt-6.1-sol(neon)"] + [
    f"{family}-{effort}"
    for family in ("gemini-4-neon", "gemini-helium")
    for effort in ("low", "medium", "high", "xhigh")
]
CASES = [
    pytest.param("allowed", "claude-opus-5-5", id="allowed-claude"),
    pytest.param("allowed-routing", "gpt-6.3-astra", id="allowed-gpt-routing"),
    *[pytest.param(source, model, id=f"{source}-{model}")
      for source in ("flag", "environment", "settings") for model in BAD],
    pytest.param("role", "gpt-6.3-astra", id="agy-role"),
    pytest.param("missing", "", id="missing-model"),
    pytest.param("local", "gemini-helium-high", id="local-settings-agy"),
    pytest.param("home", "gemini-helium-high", id="home-settings-agy"),
    pytest.param("config-dir", "gemini-helium-high", id="config-dir-settings-refused"),
    pytest.param("allowed-config-dir", "gemini-helium-high", id="config-dir-home-ignored"),
    pytest.param("resume", "gemini-helium-high", id="resume-refused"),
    pytest.param("allowed-resume", "claude-opus-5-5", id="resume-allowed"),
    pytest.param("unparsable", "", id="settings-unparsable"),
    pytest.param("nested", "gemini-helium-high", id="settings-nested-invalid-list"),
    pytest.param("settings-env", "gemini-helium-high", id="settings-env-block"),
]


@pytest.mark.parametrize("source,model", CASES)
def test_write_launch_script_checks_route(runtime_session, team, shared_files, source, model):
    cwd = team.root / "work"
    shared_files.ensure_folder(cwd)
    name = "security-reviewer" if source == "role" else "seat"
    display = "Display-Seat"
    if source in ("allowed-routing", "role"):
        team.m = {"routing": ROUTING}
    selected = model if source in ("allowed", "allowed-routing", "allowed-resume", "flag", "role", "missing", "resume") else "claude-opus-5-5"
    if source == "environment":
        team.env = {"CLAUDE_CODE_SUBAGENT_MODEL": model}
    if source in ("config-dir", "allowed-config-dir"):
        cfg = team.root / "cfg"
        shared_files.ensure_folder(cfg)
        if source == "config-dir":
            team.env = {"CLAUDE_CONFIG_DIR": str(cfg)}
        else:
            runtime_session.ports.env = {**runtime_session.ports.env, "CLAUDE_CONFIG_DIR": str(cfg)}
    if source in ("settings", "local", "home", "unparsable", "nested", "settings-env", "config-dir", "allowed-config-dir"):
        base = team.home if source in ("home", "allowed-config-dir") else cwd
        path = cfg / "settings.json" if source == "config-dir" else base / ".claude" / ("settings.local.json" if source == "local" else "settings.json")
        shared_files.ensure_folder(path.parent)
        value = {"lane_class": {"x": {"model": model}}} if source == "settings" else {"model": model}
        if source == "nested":
            value = {"a": {"models": {"x": 1}}, "model": model}
        if source == "settings-env":
            value = {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": model}}
        shared_files.write_text(path, "{not json" if source == "unparsable" else json.dumps(value))
    script = team.home / "launch" / f"{name}.sh"
    args = (team, name, cwd, display, "", team.root / "role.md", "", selected, "sid", source in ("resume", "allowed-resume"))
    if source.startswith("allowed"):
        assert runtime_session.write_launch_script(*args) == script
        assert shared_files.exists(script)
        return
    with pytest.raises(ModelRefused) as error:
        runtime_session.write_launch_script(*args)
    assert not shared_files.exists(script)
    text = str(error.value)
    assert display in text
    if source not in ("missing", "unparsable", "nested"):
        assert model in text
    if source in ("flag", "role", "resume", "environment", "settings", "local", "home", "unparsable", "nested",
                  "settings-env", "config-dir"):
        expected_source = {"flag": "--model", "role": "--model", "resume": "--model", "environment": "CLAUDE_CODE_SUBAGENT_MODEL"}
        assert (expected_source[source] if source in expected_source else str(path)) in text
    if source == "unparsable":
        assert "claude-opus-5-5" not in text
    if source == "nested":
        assert "(models)" in text
        assert "{'x'" not in text
        assert "refused model claude-opus-5-5" not in text
    if source == "missing":
        assert "one explicit model required" in text
        assert "model None" not in text
    if source in ("local", "home", "resume") or (source != "nested" and (model.startswith("gemini-4-neon-") or model.startswith("gemini-helium-"))):
        assert "agy" in text


def test_write_launch_script_checks_inline_settings(runtime_session, team, shared_files, monkeypatch):
    monkeypatch.setattr(runtime_session, "launch_settings", lambda *args: {"model": "gemini-helium-high"})
    args = (team, "seat", team.root, "Display-Seat", "", team.root / "role.md", "", "claude-opus-5-5", "sid", False)
    with pytest.raises(ModelRefused) as error:
        runtime_session.write_launch_script(*args)
    text = str(error.value)
    for token in ("Display-Seat", "gemini-helium-high", "--settings (model)", "agy"):
        assert token in text
    assert not shared_files.exists(team.home / "launch" / "seat.sh")
