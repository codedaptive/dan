# codechi:test zit
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from dan.adapters.files import LocalFiles
from dan.manifest.check_codex_launch import check_codex_launch
from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.harness.harness import Harness
from dan.model.harness.selection import Selection
from dan.runtime.codex_launch_argv import codex_launch_argv
from dan.runtime.codex_trust_copy import codex_trust_copy
from dan.team.install import install_record


@pytest.mark.parametrize("case", [
    pytest.param("copy", id="trust-copied"),
    pytest.param("sibling", id="hooks-sibling-refused"),
    pytest.param("hash", id="hash-recorded"),
    pytest.param("launch", id="launch-trust-stale"),
])
def test_codex_trust_copy(tmp_path, case):
    config = tmp_path / "config.toml"
    config_text = '''model_provider = "proxy"
[model_providers.proxy]
base_url = "http://proxy.invalid/v1"
env_key = "PROXY_KEY"
[plugins."ccdan@dan-toy"]
enabled = false
[mcp_servers.x]
command = "server"
args = ["--one", "two"]
startup_timeout_sec = 42
[hooks.state."ccdan@dan-toy:hooks/hooks.json:stop:0:0"]
trusted_hash = "old"
'''
    if case == "sibling":
        config_text = config_text.replace('[hooks.state.', '[hooks]\nmode = "kept"\n[hooks.state.', 1)
    config.write_text(config_text)
    profile = b'''developer_instructions = "approval text"
[plugins."ccdan@dan-toy"]
enabled = true
[hooks.state."ccdan@dan-toy:hooks/hooks.json:stop:0:0"]
trusted_hash = "sha256:stop"
trusted_content_hash = "sha256:content"
[hooks.state."ccdan@dan-toy:hooks/hooks.json:session_start:0:0"]
trusted_hash = "sha256:start"
trusted_content_hash = "sha256:content"
[hooks.state."ccdan@dan-toy:hooks/hooks.json:pre_tool_use:0:0"]
trusted_hash = "sha256:pre"
trusted_content_hash = "sha256:content"
[hooks.state."other@x:hooks/hooks.json:stop:0:0"]
trusted_hash = "sha256:other"
trusted_content_hash = "sha256:other-content"
[tui]
enabled = true
'''
    cache = tmp_path / "plugins" / "cache" / "dan-toy" / "ccdan"
    for version, content in [("0.9.0", b"old hooks 0.9.0"), ("0.10.0", b"new hooks 0.10.0")]:
        hooks = cache / version / "hooks" / "hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_bytes(content)
    files = LocalFiles()
    install_path = tmp_path / "install.toml"
    environ = {"CODEX_HOME": str(tmp_path), "PROXY_KEY": "placeholder"}
    if case == "sibling":
        with pytest.raises(ValueError, match=r"hooks\.mode"):
            codex_trust_copy(files, "toy", profile, environ=environ, install_path=install_path)
        assert config.read_bytes() == config_text.encode()
        assert not install_path.exists()
        return
    result = codex_trust_copy(files, "toy", profile, environ=environ, install_path=install_path)
    if case == "copy":
        assert tomllib.loads(config.read_text()) == {
            "model_provider": "proxy",
            "model_providers": {"proxy": {"base_url": "http://proxy.invalid/v1", "env_key": "PROXY_KEY"}},
            "plugins": {"ccdan@dan-toy": {"enabled": False}},
            "mcp_servers": {"x": {"command": "server", "args": ["--one", "two"], "startup_timeout_sec": 42}},
            "hooks": {"state": {
                "ccdan@dan-toy:hooks/hooks.json:stop:0:0": {
                    "trusted_hash": "sha256:stop", "trusted_content_hash": "sha256:content"},
                "ccdan@dan-toy:hooks/hooks.json:session_start:0:0": {
                    "trusted_hash": "sha256:start", "trusted_content_hash": "sha256:content"},
                "ccdan@dan-toy:hooks/hooks.json:pre_tool_use:0:0": {
                    "trusted_hash": "sha256:pre", "trusted_content_hash": "sha256:content"},
            }},
            "tui": {"enabled": True},
        }
        return
    recorded = install_record(install_path, files=files)["codex_hooks_sha256"]
    if case == "hash":
        assert result == recorded == "0c7233439743e0113c5fafbe87cda921fb2d266ca763739262ea4af44ea19316"
        return
    seat_profile = b'developer_instructions = "seat text"\n[plugins."ccdan@dan-toy"]\nenabled = true\n'
    argv = codex_launch_argv("/opt/codex/bin/codex", str(tmp_path),
                             codex_profile_stem("toy", "seat", seat_profile), Selection(Harness.CODEX, "gpt-5.5"))
    args = {"team": "toy", "seat": "seat", "profile": seat_profile, "config": config.read_bytes(), "argv": argv,
            "policy": CodexPolicy("proxy", {"base_url": "http://proxy.invalid/v1", "env_key": "PROXY_KEY"}),
            "environ": environ, "trusted_hooks_sha256": recorded, "team_root": str(tmp_path)}
    hooks = cache / "0.10.0" / "hooks" / "hooks.json"
    assert check_codex_launch(**args, hooks_file=hooks.read_bytes()) is None
    hooks.write_bytes(b"changed hooks")
    with pytest.raises(CodexLaunchRefused, match="^codex-trust-stale:"):
        check_codex_launch(**args, hooks_file=hooks.read_bytes())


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
        assert result.returncode == 1
        assert result.stderr.startswith("codex-trust-copy:")
        assert ("[Errno 2]" if case == "missing-profile"
                else "no valid hook approval for ccdan@dan-selected") in result.stderr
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
