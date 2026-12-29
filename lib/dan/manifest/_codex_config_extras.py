import posixpath

_TRUSTED = {"trust_level": "trusted"}


def _normal_absolute(path: str) -> bool:
    return path.startswith("/") and posixpath.normpath(path) == path


def _projects_key(projects: object, team_root: str) -> str | None:
    if not isinstance(projects, dict):
        return "projects"
    root_ok = _normal_absolute(team_root)
    stray = sorted(key for key, value in projects.items()
                   if not root_ok or not _normal_absolute(key) or value != _TRUSTED
                   or not (key == team_root or key.startswith(team_root + "/")))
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


def _marketplaces_key(team: str, marketplaces: object) -> str | None:
    if not isinstance(marketplaces, dict):
        return "marketplaces"
    name = f"dan-{team}"
    stray = sorted(set(marketplaces) - {name})
    if stray:
        return f'marketplaces."{stray[0]}"'
    if not isinstance(marketplaces.get(name, {}), dict):
        return f'marketplaces."{name}"'
    return None


def _mcp_servers_key(servers: object) -> str | None:
    if not isinstance(servers, dict):
        return "mcp_servers"
    stray = sorted(name for name, value in servers.items() if not isinstance(value, dict))
    return f"mcp_servers.{stray[0]}" if stray else None


def _codex_config_extras(team: str, config: dict, team_root: str) -> str | None:
    if "projects" in config and (key := _projects_key(config["projects"], team_root)):
        return key
    if "check_for_update_on_startup" in config and config["check_for_update_on_startup"] is not False:
        return "check_for_update_on_startup"
    if "plugins" in config and (key := _plugins_key(team, config["plugins"])):
        return key
    if "marketplaces" in config and (key := _marketplaces_key(team, config["marketplaces"])):
        return key
    if "mcp_servers" in config:
        return _mcp_servers_key(config["mcp_servers"])
    return None
