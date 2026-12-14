def config_path(ports):
    d = ports.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    return ports.expand(d) / "teams.toml" if d else ports.home / ".config" / "codeteam2" / "teams.toml"
