import hashlib
import tomllib
from collections.abc import Mapping, Sequence

from dan.manifest._codex_argv import _codex_argv
from dan.manifest._codex_config_keys import _codex_config_keys
from dan.manifest._codex_profile_keys import _codex_profile_keys
from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.model.codex_launch_refused import CodexLaunchRefused


def _parsed(seat: str, data: bytes, reason: str) -> dict:
    try:
        return tomllib.loads(data.decode())
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise CodexLaunchRefused(seat, reason, str(error)) from error


def _policy(seat: str, data: bytes | None) -> CodexPolicy:
    if data is None:
        raise CodexLaunchRefused(seat, "policy-missing", "~/.codeteam/codex-launch-policy.toml")
    table = _parsed(seat, data, "policy-not-toml")
    name = table.get("model_provider")
    providers = table.get("model_providers")
    if (set(table) != {"model_provider", "model_providers"} or not isinstance(providers, dict)
            or list(providers) != [name] or not isinstance(providers[name], dict)):
        raise CodexLaunchRefused(seat, "policy-shape",
                                 "expected model_provider plus its one [model_providers.<name>] table")
    return CodexPolicy(name, providers[name])


def _policy_env(policy: CodexPolicy) -> list[object]:
    headers = policy.pinned.get("env_http_headers", {})
    return [name for name in (policy.pinned.get("env_key"), *headers.values()) if name is not None]


def _trust(hooks_file: bytes, trusted_hooks_sha256: str | None) -> tuple[str, str] | None:
    if hashlib.sha256(hooks_file).hexdigest() == trusted_hooks_sha256:
        return None
    return "codex-trust-stale", "the hooks file's sha256 differs from the hash recorded at the approval step"


def check_codex_launch(team: str, seat: str, profile: bytes, config: bytes, argv: Sequence[str], *,
                       policy: bytes | None, environ: Mapping[str, str], hooks_file: bytes,
                       trusted_hooks_sha256: str | None, project_dirs: frozenset[str], effort: str | None) -> None:
    pinned = _policy(seat, policy)
    unset = [name for name in _policy_env(pinned) if not environ.get(name, "").strip()]
    if unset:
        raise CodexLaunchRefused(seat, "policy-env-unset", str(unset[0]))
    profile_table = _parsed(seat, profile, "profile-not-toml")
    config_table = _parsed(seat, config, "config-not-toml")
    key = _codex_profile_keys(team, profile_table, effort)
    if key:
        raise CodexLaunchRefused(seat, "profile-key", key)
    refusal = (_codex_config_keys(team, config_table, pinned, project_dirs)
               or _trust(hooks_file, trusted_hooks_sha256)
               or _codex_argv(argv, codex_profile_stem(team, seat, profile)))
    if refusal:
        raise CodexLaunchRefused(seat, *refusal)
