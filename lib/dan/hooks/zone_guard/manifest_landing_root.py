from dan.manifest.reader import landing_root


def manifest_landing_root(ctx, manifest: dict) -> str:
    """The landing root `manifest` gives, named after the file ctx.manifest resolves to."""
    return landing_root(manifest, ctx.resolved(ctx.expanded(ctx.manifest)).stem)
