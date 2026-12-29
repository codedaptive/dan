# codechi:test zut
import errno
import os
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.read_codex_policy import read_codex_policy
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.errors import FileError
from dan.ports.files import Files


POLICY = '''model_provider = "proxy_a"
[model_providers.proxy_a]
name = "Example proxy"
base_url = "https://proxy.invalid/v1"
wire_api = "responses"
env_key = "PROXY_KEY"
[model_providers.proxy_a.env_http_headers]
X-Proxy-Auth = "PROXY_HEADER"
X-Client = "CLIENT_NAME"
'''
PINNED = CodexPolicy("proxy_a", {
    "name": "Example proxy",
    "base_url": "https://proxy.invalid/v1",
    "wire_api": "responses",
    "env_key": "PROXY_KEY",
    "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER", "X-Client": "CLIENT_NAME"},
})
SENTINEL = "synthetic-secret-never-disclose-82d7"


@pytest.mark.parametrize("home,content,expected", [
    pytest.param(Path("/synthetic/alice"), POLICY, PINNED, id="exact-pins"),
    pytest.param(Path("/other/home"), POLICY, PINNED, id="supplied-home"),
    pytest.param(Path("/synthetic/alice"), None, None, id="missing"),
    pytest.param(Path("/synthetic/alice"), f'broken = "{SENTINEL}', "refused", id="invalid-toml-safe"),
    pytest.param(Path("/synthetic/alice"), "", "refused", id="empty"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('model_provider = "proxy_a"\n', ""), "refused", id="missing-provider"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('model_provider = "proxy_a"', 'model_provider = 7'), "refused", id="provider-not-string"),
    pytest.param(Path("/synthetic/alice"), 'model_provider = "proxy_a"\nmodel_providers = "wrong"\n', "refused", id="providers-not-table"),
    pytest.param(Path("/synthetic/alice"), 'model_provider = "proxy_a"\n[model_providers]\nproxy_a = "wrong"\n', "refused", id="provider-not-table"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('name = "Example proxy"\n', ""), "refused", id="missing-name"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('base_url = "https://proxy.invalid/v1"\n', ""), "refused", id="missing-base-url"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('wire_api = "responses"\n', ""), "refused", id="missing-wire-api"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"\n', ""),
                 CodexPolicy("proxy_a", {"name": "Example proxy", "base_url": "https://proxy.invalid/v1",
                                         "wire_api": "responses", "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER", "X-Client": "CLIENT_NAME"}}), id="header-only"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"\n', '').replace('X-Proxy-Auth = "PROXY_HEADER"\nX-Client = "CLIENT_NAME"\n', ''), "refused", id="header-only-empty"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('X-Proxy-Auth = "PROXY_HEADER"\nX-Client = "CLIENT_NAME"\n', ''),
                 CodexPolicy("proxy_a", {"name": "Example proxy", "base_url": "https://proxy.invalid/v1",
                                         "wire_api": "responses", "env_key": "PROXY_KEY", "env_http_headers": {}}), id="key-empty-headers"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = " "'), "refused", id="env-key-blank"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = "PROXY_KEY"\nrequires_openai_auth = false'),
                 CodexPolicy("proxy_a", {"name": "Example proxy", "base_url": "https://proxy.invalid/v1",
                                         "wire_api": "responses", "env_key": "PROXY_KEY", "requires_openai_auth": False,
                                         "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER", "X-Client": "CLIENT_NAME"}}), id="auth-false"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"\n', 'requires_openai_auth = false\n'),
                 CodexPolicy("proxy_a", {"name": "Example proxy", "base_url": "https://proxy.invalid/v1",
                                         "wire_api": "responses", "requires_openai_auth": False,
                                         "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER", "X-Client": "CLIENT_NAME"}}), id="header-only-auth-false"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = "PROXY_KEY"\nrequires_openai_auth = true'), "refused", id="auth-true"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = "PROXY_KEY"\nrequires_openai_auth = 0'), "refused", id="auth-zero"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = "PROXY_KEY"\nrequires_openai_auth = "false"'), "refused", id="auth-string"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = "PROXY_KEY"\nunknown = false'), "refused", id="unknown-provider-key"),
    pytest.param(Path("/synthetic/alice"), POLICY.split('[model_providers.proxy_a.env_http_headers]')[0], "refused", id="missing-headers"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('name = "Example proxy"', 'name = 1'), "refused", id="name-not-string"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('base_url = "https://proxy.invalid/v1"', 'base_url = 1'), "refused", id="base-url-not-string"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('wire_api = "responses"', 'wire_api = 1'), "refused", id="wire-api-not-string"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('env_key = "PROXY_KEY"', 'env_key = 1'), "refused", id="env-key-not-string"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('[model_providers.proxy_a.env_http_headers]\nX-Proxy-Auth = "PROXY_HEADER"\nX-Client = "CLIENT_NAME"', 'env_http_headers = "wrong"'), "refused", id="headers-not-table"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('X-Proxy-Auth = "PROXY_HEADER"', 'X-Proxy-Auth = 1'), "refused", id="header-value-not-string"),
    pytest.param(Path("/synthetic/alice"), POLICY.replace('model_provider = "proxy_a"', 'model_provider = "proxy_b"'), "refused", id="provider-mismatch"),
    pytest.param(Path("/synthetic/alice"), POLICY + '\n[model_providers.proxy_b]\nname = "Other"\n', "refused", id="second-provider"),
])
def test_read_codex_policy(home, content, expected, monkeypatch, capsys):
    path = home / ".codeteam" / "codex-launch-policy.toml"
    files = Mock(spec=Files)

    def read(requested, **kwargs):
        assert Path(requested) == path
        if content is None:
            raise FileError(errno.ENOENT, "missing", str(requested))
        return content

    def exists(requested):
        assert Path(requested) == path
        return content is not None

    files.exists.side_effect = exists
    files.read_text.side_effect = read
    files.read_bytes.side_effect = lambda requested, **kwargs: read(requested, **kwargs).encode()
    environment = MagicMock()
    environment.get.return_value = SENTINEL
    environment.__getitem__.return_value = SENTINEL
    result = None
    refusal = None
    with monkeypatch.context() as patch:
        patch.setattr(os, "environ", environment)
        try:
            result = read_codex_policy(files, home)
        except CodexLaunchRefused as exc:
            refusal = exc

    if expected == "refused":
        assert refusal is not None
        assert refusal.reason
        assert SENTINEL not in str(refusal)
        assert SENTINEL not in refusal.reason
        assert SENTINEL not in refusal.detail
    else:
        assert refusal is None
        assert result == expected
    assert files.method_calls
    assert {call[0] for call in files.method_calls} <= {"exists", "read_text", "read_bytes"}
    if content is not None:
        assert files.read_text.called or files.read_bytes.called
    environment.get.assert_not_called()
    environment.__getitem__.assert_not_called()
    captured = capsys.readouterr()
    assert SENTINEL not in captured.out
    assert SENTINEL not in captured.err
