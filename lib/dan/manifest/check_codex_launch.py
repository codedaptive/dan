from __future__ import annotations

import hashlib
import tomllib
from collections.abc import Mapping, Sequence

from dan.manifest._codex_argv import _codex_argv
from dan.manifest._codex_config_keys import _codex_config_keys
from dan.manifest._codex_profile_keys import _codex_profile_keys
from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.model.codex_launch_refused import CodexLaunchRefused


def _parsed(data: bytes, reason: str) -> dict:
    try:
        return tomllib.loads(data.decode())
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise CodexLaunchRefused(reason, str(error)) from error


def _policy_env(policy: CodexPolicy) -> list[object]:
    headers = policy.pinned.get("env_http_headers", {})
    return [name for name in (policy.pinned.get("env_key"), *headers.values()) if name is not None]


def _trust(hooks_file: bytes, trusted_hooks_sha256: str | None) -> tuple[str, str] | None:
    if hashlib.sha256(hooks_file).hexdigest() == trusted_hooks_sha256:
        return None
    return "codex-trust-stale", "the hooks file's sha256 differs from the hash recorded at the approval step"


def check_codex_launch(team: str, seat: str, profile: bytes, config: bytes, argv: Sequence[str], *,
                       policy: CodexPolicy | None, environ: Mapping[str, str],
                       hooks_file: bytes, trusted_hooks_sha256: str | None, team_root: str,
                       approved_repo_root: str | None = None) -> None:
    if policy is None:
        raise CodexLaunchRefused("policy-missing", "~/.codeteam/codex-launch-policy.toml")
    unset = [name for name in _policy_env(policy) if not environ.get(name, "").strip()]
    if unset:
        raise CodexLaunchRefused("policy-env-unset", str(unset[0]))
    profile_table = _parsed(profile, "profile-not-toml")
    config_table = _parsed(config, "config-not-toml")
    key = _codex_profile_keys(team, profile_table)
    if key:
        raise CodexLaunchRefused("profile-key", key)
    refusal = (_codex_config_keys(team, config_table, policy, team_root, approved_repo_root)
               or _trust(hooks_file, trusted_hooks_sha256)
               or _codex_argv(argv, codex_profile_stem(team, seat, profile)))
    if refusal:
        raise CodexLaunchRefused(*refusal)
