import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest


@pytest.mark.parametrize("case", ["default", "override", "missing-profile", "other-team-only"])
def test_codex_trust_copy_command(tmp_path, case):
    home = tmp_path / "home"
    home.mkdir()
    codex_home = tmp_path / "team-codex"
    codex_home.mkdir()
    manifest = tmp_path / "selected.toml"
    manifest.write_text(f'product = "display-product"\nrepo = "{tmp_path}"\nbase = "main"\n'
                        f'worktree_root = "{tmp_path / "team-root"}"\n')
    config = codex_home / "config.toml"
    original = '''model_provider = "proxy"
check_for_update_on_startup = false
[model_providers.proxy]
base_url = "http://proxy.invalid/v1"
[plugins."ccdan@dan-selected"]
enabled = false
[mcp_servers.example]
command = "server"
[hooks.state."ccdan@dan-selected:old"]
trusted_hash = "old"
[tui]
enabled = false
'''
    config.write_text(original)
    hooks = codex_home / "plugins/cache/dan-selected/ccdan/0.10.0/hooks/hooks.json"
    hooks.parent.mkdir(parents=True)
    hooks.write_bytes(b"new hooks 0.10.0")
    profile = tmp_path / "approval.toml"
    profile_text = '''developer_instructions = "not copied"
[hooks.state."ccdan@dan-other:hooks/hooks.json:stop:0:0"]
trusted_hash = "other"
'''
    if case != "other-team-only":
        profile_text += '''[hooks.state."ccdan@dan-selected:hooks/hooks.json:stop:0:0"]
trusted_hash = "approved"
trusted_content_hash = "content"
'''
    profile_text += '[tui]\nenabled = true\n'
    if case != "missing-profile":
        profile.write_text(profile_text)
    host_install = home / ".codeteam/install.toml"
    host_install.parent.mkdir()
    host_original = '[codex]\nhooks_sha256 = "host-old"\n[branches]\nmain = "stable"\n'
    host_install.write_text(host_original)
    override = tmp_path / "override.toml"
    override_original = '[codex]\nhooks_sha256 = "override-old"\n[branches]\nmain = "custom"\n'
    override.write_text(override_original)
    argv = [sys.executable, str(Path(__file__).resolve().parents[3] / "bin/ccdan"),
            "codex-trust-copy", str(manifest), str(profile)]
    if case != "default":
        argv += ["--install-path", str(override)]
    result = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True,
                            env={"HOME": str(home), "CODEX_HOME": str(codex_home),
                                 "PATH": os.environ.get("PATH", "/usr/bin:/bin")})
    if case in {"missing-profile", "other-team-only"}:
        assert result.returncode != 0
        assert "approval" in (result.stderr + result.stdout).lower()
        assert config.read_text() == original
        assert host_install.read_text() == host_original
        assert override.read_text() == override_original
        return
    assert result.returncode == 0, result.stderr
    assert tomllib.loads(config.read_text()) == {
        "model_provider": "proxy", "check_for_update_on_startup": False,
        "model_providers": {"proxy": {"base_url": "http://proxy.invalid/v1"}},
        "plugins": {"ccdan@dan-selected": {"enabled": False}},
        "mcp_servers": {"example": {"command": "server"}},
        "hooks": {"state": {"ccdan@dan-selected:hooks/hooks.json:stop:0:0": {
            "trusted_hash": "approved", "trusted_content_hash": "content"}}},
        "tui": {"enabled": True},
    }
    record = host_install if case == "default" else override
    assert tomllib.loads(record.read_text()) == {
        "codex": {"hooks_sha256": "0c7233439743e0113c5fafbe87cda921fb2d266ca763739262ea4af44ea19316"},
        "branches": {"main": "stable" if case == "default" else "custom"},
    }
    if case == "override":
        assert host_install.read_text() == host_original
    else:
        assert override.read_text() == override_original
