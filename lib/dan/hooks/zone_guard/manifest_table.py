"""The team manifest as a table: the file ctx.manifest names, parsed with tomllib.

idle_mode, charter, designer_seat, docs_seat, workshop_refusal and integrator_session read their keys from it. A
manifest that cannot be read or parsed reads as an empty table, so each caller answers as if its key were unset.

jin_team and generated_write let deeply nested input raise. Only generated_write caches the result.
"""


def manifest_table(ctx) -> dict:
    """The parsed manifest; {} when it is missing, unreadable, unparsable, not UTF-8 or nested too deep. Never
    raises."""
    try:
        return ctx.ports.files.read_manifest(ctx.manifest)
    # OSError: missing or unreadable; ValueError: reader.TOMLDecodeError and a non-UTF-8 file; RuntimeError:
    # RecursionError on a manifest nested too deep.
    except (OSError, ValueError, RuntimeError):
        return {}


def cached_manifest(ctx) -> dict:
    """The parsed manifest (zone_guard.manifest names it), read on first use; {} when it cannot be read or parsed,
    which every reader takes as a team with no [land] settings."""
    if ctx.state._MANIFEST is None:
        try:
            ctx.state._MANIFEST = ctx.ports.files.read_manifest(ctx.manifest, binary=True)
        except (OSError, ValueError):
            ctx.state._MANIFEST = {}
    return ctx.state._MANIFEST
