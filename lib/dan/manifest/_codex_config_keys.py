from dan.manifest._codex_config_extras import _codex_config_extras
from dan.manifest.codex_policy import CodexPolicy

_ROUTING = ("model", "profile", "profiles", "oss_provider")
_ALLOWED = {"model_provider", "model_providers", "hooks", "tui", "projects", "check_for_update_on_startup", "plugins",
            "mcp_servers", "marketplaces", "features", "agents"}


def _hooks_key(team: str, hooks: object) -> str | None:
    if not isinstance(hooks, dict) or set(hooks) - {"state"}:
        return "hooks"
    state = hooks.get("state", {})
    if not isinstance(state, dict):
        return "hooks.state"
    prefix = f"ccdan@dan-{team}:"
    stray = sorted(key for key, value in state.items() if not key.startswith(prefix) or not isinstance(value, dict))
    return f'hooks.state."{stray[0]}"' if stray else None


def _codex_config_keys(team: str, config: dict, policy: CodexPolicy,
                       project_dirs: frozenset[str]) -> tuple[str, str] | None:
    routing = [key for key in _ROUTING if key in config]
    if routing:
        return "config-routing-key", routing[0]
    if config.get("model_provider") != policy.provider:
        return "config-provider", "model_provider"
    providers = config.get("model_providers")
    if not isinstance(providers, dict) or providers.get(policy.provider) != policy.pinned:
        return "config-provider", f"model_providers.{policy.provider}"
    others = sorted(set(providers) - {policy.provider})
    if others:
        return "config-second-provider", f"model_providers.{others[0]}"
    extra = sorted(set(config) - _ALLOWED)
    if extra:
        return "config-key", extra[0]
    key = _hooks_key(team, config.get("hooks", {})) or _codex_config_extras(team, config, project_dirs)
    return ("config-key", key) if key else None
