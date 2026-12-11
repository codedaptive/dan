"""The `~ease:<key>` motion word for a gauge, or None with motion off."""


def _ease(motion, key):
    return f"~ease:{key}" if motion else None
