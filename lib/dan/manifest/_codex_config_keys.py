from __future__ import annotations

from collections.abc import Mapping

from dan.manifest._codex_config_extras import _codex_config_extras
from dan.manifest.codex_policy import CodexPolicy

_ROUTING = ("model", "profile", "profiles", "oss_provider")
_ALLOWED = {"model_provider", "model_providers", "hooks", "tui", "projects", "check_for_update_on_startup", "plugins",
            "marketplaces", "features", "agents", "mcp_servers"}


def _hooks_key(team: str, hooks: object) -> str | None:
    if not isinstance(hooks, dict) or set(hooks) - {"state"}:
        return "hooks"
    state = hooks.get("state", {})
    if not isinstance(state, dict):
        return "hooks.state"
    prefix = f"ccdan@dan-{team}:"
    stray = sorted(key for key, value in state.items() if not key.startswith(prefix) or not isinstance(value, dict))
    return f'hooks.state."{stray[0]}"' if stray else None


def _is_exact(table: object, pinned: Mapping[str, object]) -> bool:
    return table == pinned and all(type(table[key]) is type(value) for key, value in pinned.items())


def _codex_config_keys(team: str, config: dict, policy: CodexPolicy, team_root: str,
                       approved_repo_root: str | None) -> tuple[str, str] | None:
    routing = [key for key in _ROUTING if key in config]
    if routing:
        return "config-routing-key", routing[0]
    if config.get("model_provider") != policy.provider:
        return "config-provider", "model_provider"
    providers = config.get("model_providers")
    if not isinstance(providers, dict) or not _is_exact(providers.get(policy.provider), policy.pinned):
        return "config-provider", f"model_providers.{policy.provider}"
    others = sorted(set(providers) - {policy.provider})
    if others:
        return "config-second-provider", f"model_providers.{others[0]}"
    extra = sorted(set(config) - _ALLOWED)
    if extra:
        return "config-key", extra[0]
    key = (_hooks_key(team, config.get("hooks", {}))
           or _codex_config_extras(team, config, team_root, approved_repo_root))
    return ("config-key", key) if key else None
