from dan.manifest import reader


def jin_team(ctx) -> bool:
    """True when this team's manifest lists "jin.toml" in its [land] root_files: the team keeps its receipts with
    ccjin, so only ccjin writes under validation/jin/ (SPEC-tatertot-stage5 section 5, Guard). A manifest that cannot
    be opened, decoded or parsed gives False, and the team's writes are judged as for any other team."""
    try:
        data = ctx.ports.files.read_manifest(ctx.manifest, binary=True)
    except (OSError, ValueError):   # TOMLDecodeError and a non-UTF-8 file's UnicodeDecodeError are both ValueError
        return False
    return reader.uses_jin(data, strict=True)
