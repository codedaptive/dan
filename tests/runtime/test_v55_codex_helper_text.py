# codechi:test zut
import pytest

from dan.runtime.codex_helper_text import codex_helper_text


@pytest.mark.parametrize("manifest,key,codex", [
    pytest.param({"orc_harness": "codex", "orc_name": "Orc-Display"}, "orc", True, id="orc-codex"),
    pytest.param({"assistants": [{"name": "Reviewer", "harness": "codex"}]}, "Reviewer", True, id="assistant-codex"),
    pytest.param({"lanes": [{"name": "runtime", "harness": "codex"}]}, "runtime", True, id="lane-codex"),
    pytest.param({"lane_class": {"build": {"lanes": ["runtime"], "harness": "codex"}}}, "runtime", True, id="lane-class-codex"),
    pytest.param({"orc_harness": "claude_code"}, "orc", False, id="orc-claude"),
    pytest.param({"assistants": [{"name": "Reviewer", "harness": "agy"}]}, "Reviewer", False, id="assistant-agy"),
    pytest.param({"lanes": [{"name": "runtime", "harness": "grok"}]}, "runtime", False, id="lane-grok"),
])
def test_codex_helper_text(manifest, key, codex):
    text = codex_helper_text(manifest, key)
    if not codex:
        assert text == ""
        return
    assert f"codeteam2 helper {key} <agent> <prompt>" in text
    assert "claude -p" in text
    assert "spawn_agent" in text
    assert "CODEX_HOME" in text
    assert "codeteam2 helper Orc-Display" not in text
