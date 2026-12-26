from dan.hooks.zone_guard.manifest_fault import ManifestFault
from dan.hooks.zone_guard.staff_session import staff_session


def director_seat(ctx) -> bool | ManifestFault:
    """Whether the manifest names this session a Director; a ManifestFault when a staff session's manifest cannot be
    read. A fault is truthy: test isinstance first."""
    if not ctx.LANE:
        return False
    try:
        manifest = ctx.ports.files.read_manifest(ctx.manifest)
    except (OSError, ValueError, RuntimeError) as error:
        if not staff_session(ctx):
            return False
        return ManifestFault(str(ctx.manifest), " ".join(str(error).split()) or type(error).__name__)
    assistants = manifest.get("assistants") if isinstance(manifest, dict) else None
    return isinstance(assistants, list) and any(
        isinstance(entry, dict) and entry.get("name") == ctx.LANE and entry.get("agent") == "director"
        for entry in assistants)
