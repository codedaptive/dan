from __future__ import annotations

import posixpath

_TRUSTED = {"trust_level": "trusted"}


def _normal_absolute(path: str) -> bool:
    return path.startswith("/") and posixpath.normpath(path) == path


def _projects_key(projects: object, team_root: str, approved_repo_root: str | None) -> str | None:
    if not isinstance(projects, dict):
        return "projects"
    root_ok = _normal_absolute(team_root)
    stray = sorted(key for key, value in projects.items()
                   if not root_ok or not _normal_absolute(key) or value != _TRUSTED
                   or not (key in (team_root, approved_repo_root) or key.startswith(team_root + "/")))
    return f'projects."{stray[0]}"' if stray else None


def _plugins_key(team: str, plugins: object) -> str | None:
    if not isinstance(plugins, dict):
        return "plugins"
    name = f"ccdan@dan-{team}"
    stray = sorted(set(plugins) - {name})
    if stray:
        return f'plugins."{stray[0]}"'
    entry = plugins.get(name)
    if not isinstance(entry, dict) or set(entry) != {"enabled"} or entry["enabled"] is not False:
        return f'plugins."{name}"'
    return None


def _mcp_servers_key(servers: object) -> str | None:
    if not isinstance(servers, dict):
        return "mcp_servers"
    stray = sorted(name for name, value in servers.items() if not isinstance(value, dict))
    return f"mcp_servers.{stray[0]}" if stray else None


def _marketplaces_key(team: str, markets: object, team_root: str) -> str | None:
    if not isinstance(markets, dict):
        return "marketplaces"
    name = f"dan-{team}"
    stray = sorted(set(markets) - {name})
    if stray:
        return f'marketplaces."{stray[0]}"'
    installed = {"source_type": "local", "source": f"{team_root}/team/codex"}
    if not _normal_absolute(team_root) or markets.get(name) != installed:
        return f'marketplaces."{name}"'
    return None


def _features_key(features: object) -> str | None:
    if not isinstance(features, dict):
        return "features"
    stray = sorted(set(features) - {"multi_agent_v2"})
    if stray:
        return f"features.{stray[0]}"
    entry = features.get("multi_agent_v2")
    if not isinstance(entry, dict) or set(entry) != {"enabled"} or entry["enabled"] is not True:
        return "features.multi_agent_v2"
    return None


def _agents_key(agents: object) -> str | None:
    if not isinstance(agents, dict) or set(agents) != {"max_depth"}:
        return "agents"
    depth = agents["max_depth"]
    return None if type(depth) is int and depth > 0 else "agents.max_depth"


def _codex_config_extras(team: str, config: dict, team_root: str, approved_repo_root: str | None) -> str | None:
    checks = {
        "projects": lambda value: _projects_key(value, team_root, approved_repo_root),
        "check_for_update_on_startup": lambda value: None if value is False else "check_for_update_on_startup",
        "plugins": lambda value: _plugins_key(team, value),
        "marketplaces": lambda value: _marketplaces_key(team, value, team_root),
        "features": _features_key,
        "agents": _agents_key,
        "mcp_servers": _mcp_servers_key,
    }
    return next((key for name, check in checks.items() if name in config and (key := check(config[name]))), None)
