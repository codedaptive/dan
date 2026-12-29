def _codex_profile_keys(team: str, profile: dict, effort: str | None) -> str | None:
    plugin = f"ccdan@dan-{team}"
    extra = sorted(set(profile) - {"developer_instructions", "plugins", "model_reasoning_effort"})
    if extra:
        return extra[0]
    if "model_reasoning_effort" in profile and profile["model_reasoning_effort"] != effort:
        return "model_reasoning_effort"
    if not isinstance(profile.get("developer_instructions"), str):
        return "developer_instructions"
    plugins = profile.get("plugins")
    if not isinstance(plugins, dict) or set(plugins) != {plugin}:
        return "plugins"
    if plugins[plugin] != {"enabled": True} or plugins[plugin]["enabled"] is not True:
        return f'plugins."{plugin}"'
    return None
