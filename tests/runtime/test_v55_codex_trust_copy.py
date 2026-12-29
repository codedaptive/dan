import tomllib

import pytest

from dan.runtime.init.codex_config import codex_config


@pytest.mark.parametrize("original,approved,refused,with_tui", [
    pytest.param(
        b'model = "example"\n',
        b'model = "example"\n[tui]\nnotifications = true\n'
        b'[hooks.state."ccdan@dan-alpha:one"]\ntrusted = true\n'
        b'[hooks.state."ccdan@dan-beta:other"]\ntrusted = true\n',
        False, True, id="copy-team-trust-and-tui-only"),
    pytest.param(
        b'model = "example"\n',
        b'model = "example"\n[hooks.state."ccdan@dan-alpha:one"]\ntrusted = true\n',
        False, False, id="copy-without-tui"),
    pytest.param(b'model = "example"\n', b'model = "different"\n', True, False,
                 id="refuse-other-setting-change"),
    pytest.param(b'[hooks]\nenabled = true\n', b'[hooks]\nenabled = true\n', True, False,
                 id="refuse-extra-hooks-key"),
])
def test_codex_config(tmp_path, original, approved, refused, with_tui):
    projects = [tmp_path / "seat", tmp_path / "team root", tmp_path / "launch"]
    if refused:
        with pytest.raises(ValueError):
            codex_config(original, approved, "alpha", projects)
        return
    output = codex_config(original, approved, "alpha", projects)
    assert isinstance(output, bytes)
    result = tomllib.loads(output.decode())
    expected = {
        "model": "example",
        "hooks": {"state": {"ccdan@dan-alpha:one": {"trusted": True}}},
        "projects": {str(path): {"trust_level": "trusted"} for path in projects},
    }
    if with_tui:
        expected["tui"] = {"notifications": True}
    assert result == expected
