# landing_message: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landing_message(wo: str, zone: str, log_text: str) -> str:
    return f"{wo} ({zone})\n\n{log_text}\n\nWork-Order: {wo}\nZone: {zone}\n{TRAILER}\n"
