# codechi:test zit
import hashlib

import pytest

from dan.adapters.files import LocalFiles
from dan.manifest.codex_policy import CodexPolicy
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.harness.harness import Harness
from dan.model.harness.selection import Selection
from dan.runtime.codex_profile_write import codex_profile_write


@pytest.mark.parametrize("routing,home,project,approved,refusal", [
    pytest.param(False, True, None, False, None, id="written"),
    pytest.param(True, True, None, False, "config-routing-key", id="refused"),
    pytest.param(False, False, None, False, "codex-home-unset", id="no-team-home"),
    pytest.param(False, True, "/w/repository", True, None, id="approved-external-root"),
    pytest.param(False, True, "/w/repository", False, "config-key", id="external-root-not-approved"),
    pytest.param(False, True, "/w/other", True, "config-key", id="external-sibling-refused"),
    pytest.param(False, True, "/w/repository/nested", True, "config-key", id="external-descendant-refused"),
])
def test_codex_profile_write(tmp_path, routing, home, project, approved, refusal):
    config = b'model_provider = "proxy"\n[model_providers.proxy]\nbase_url = "http://proxy.invalid/v1"\n'
    if routing:
        config = b'model = "x"\n' + config
    if project:
        config += f'[projects."{project}"]\ntrust_level = "trusted"\n'.encode()
    (tmp_path / "config.toml").write_bytes(config)
    hooks = b'{"hooks": {}}'
    args = {
        "environ": {"CODEX_HOME": str(tmp_path)} if home else {"HOME": str(tmp_path / "user")},
        "codex": "/opt/codex/bin/codex",
        "folder": "/w/team/lead", "selection": Selection(Harness.CODEX, "gpt-5.5"),
        "policy": CodexPolicy("proxy", {"base_url": "http://proxy.invalid/v1"}),
        "hooks_file": hooks, "trusted_hooks_sha256": hashlib.sha256(hooks).hexdigest(),
        "team_root": "/w/team",
    }
    if approved:
        args["approved_repo_root"] = "/w/repository"
    if refusal:
        with pytest.raises(CodexLaunchRefused, match=f"^{refusal}:"):
            codex_profile_write(LocalFiles(), "acme", "lead", 'Be the lead.\nRules "quoted".', **args)
        assert not list(tmp_path.rglob("dan-*.config.toml"))
        return
    expected = (b'developer_instructions = "Be the lead.\\nRules \\"quoted\\"."\n'
                b'[plugins."ccdan@dan-acme"]\nenabled = true\n')
    path = codex_profile_write(LocalFiles(), "acme", "lead", 'Be the lead.\nRules "quoted".', **args)
    assert path.name == f'dan-acme-lead-{hashlib.sha256(expected).hexdigest()}.config.toml'
    assert path == tmp_path / path.name
    assert path.read_bytes() == expected
    assert path.stat().st_mode & 0o777 == 0o444
    assert set(tmp_path.iterdir()) == {tmp_path / "config.toml", path}
