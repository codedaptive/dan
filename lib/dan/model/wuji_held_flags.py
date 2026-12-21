from collections.abc import Mapping


def _patterns(option: str, patterns: list[str]) -> list[str]:
    if not patterns:
        return [f"{option}-none"]
    return [arg for pattern in patterns for arg in (option, pattern)]


def held_flags(config: Mapping) -> list[str]:
    flags = []
    for key, option in (("cap_bytes", "--cap-bytes"), ("floor_bytes", "--floor-bytes")):
        if key in config:
            flags.extend((option, str(config[key])))
    formatter = config.get("formatter")
    if formatter is not None:
        for word in formatter["command"]:
            flags.extend(("--formatter", word))
        flags.extend(("--formatter-timeout", str(formatter["timeout_seconds"])))
    for key, option in (("save_refuse", "--save-refuse"), ("receipts", "--receipts")):
        if key in config:
            flags.extend(_patterns(option, config[key]))
    if "moot" in config:
        flags.append("--moot" if config["moot"] else "--moot-off")
    return flags
