# codechi:test zit
import tomllib

import pytest

from dan.adapters.files import LocalFiles
from dan.manifest.check_codex_launch import check_codex_launch
from dan.manifest.codex_launch_refused import CodexLaunchRefused
from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.model.harness.harness import Harness
from dan.model.harness.selection import Selection
from dan.runtime.codex_launch_argv import codex_launch_argv
from dan.runtime.codex_trust_copy import codex_trust_copy
from dan.team.install import install_record


@pytest.mark.parametrize("case", [
    pytest.param("copy", id="trust-copied"),
    pytest.param("sibling", id="hooks-sibling-kept"),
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
    if case == "sibling":
        assert tomllib.loads(config.read_text())["hooks"] == {
            "mode": "kept",
            "state": {
                "ccdan@dan-toy:hooks/hooks.json:stop:0:0": {
                    "trusted_hash": "sha256:stop", "trusted_content_hash": "sha256:content"},
                "ccdan@dan-toy:hooks/hooks.json:session_start:0:0": {
                    "trusted_hash": "sha256:start", "trusted_content_hash": "sha256:content"},
                "ccdan@dan-toy:hooks/hooks.json:pre_tool_use:0:0": {
                    "trusted_hash": "sha256:pre", "trusted_content_hash": "sha256:content"},
            },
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
