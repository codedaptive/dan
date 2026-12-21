from collections.abc import Mapping


def validate_command(manifest: Mapping) -> str | None:
    command = manifest.get("validate")
    return command if isinstance(command, str) and command.strip() else None
