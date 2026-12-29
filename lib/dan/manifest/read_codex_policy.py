from __future__ import annotations

import errno
import tomllib
from pathlib import Path

from dan.manifest.codex_policy import CodexPolicy
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.errors import FileError, TextError
from dan.ports.files import Files

_SHOWN = "~/.codeteam/codex-launch-policy.toml"
_STRING_PINS = ("name", "base_url", "wire_api", "env_key")


def _nonblank(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_pinned_table(table: object) -> bool:
    if not isinstance(table, dict) or set(table) != {*_STRING_PINS, "env_http_headers"}:
        return False
    headers = table["env_http_headers"]
    if not isinstance(headers, dict):
        return False
    return all(map(_nonblank, (*(table[key] for key in _STRING_PINS), *headers, *headers.values())))


def _policy(document: dict) -> CodexPolicy:
    provider = document.get("model_provider")
    providers = document.get("model_providers")
    if set(document) != {"model_provider", "model_providers"} or not _nonblank(provider) \
            or not isinstance(providers, dict):
        raise CodexLaunchRefused("policy-shape", _SHOWN)
    if set(providers) != {provider}:
        raise CodexLaunchRefused("policy-provider", _SHOWN)
    if not _is_pinned_table(providers[provider]):
        raise CodexLaunchRefused("policy-shape", _SHOWN)
    return CodexPolicy(provider, providers[provider])


def read_codex_policy(files: Files, home: Path) -> CodexPolicy | None:
    """Return the host's Codex launch policy under home, or None when the policy file does not exist."""
    try:
        document = tomllib.loads(files.read_text(home / ".codeteam" / "codex-launch-policy.toml"))
    except FileError as error:
        if error.errno == errno.ENOENT:
            return None
        raise CodexLaunchRefused("policy-unreadable", _SHOWN) from None
    except (TextError, tomllib.TOMLDecodeError):
        raise CodexLaunchRefused("policy-not-toml", _SHOWN) from None
    return _policy(document)
