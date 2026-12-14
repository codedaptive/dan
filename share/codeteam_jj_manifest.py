"""codeteam_jj_manifest: read a team manifest, for codeteam_jj.codeteam_jj_manifest."""

from dan.manifest import reader

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def codeteam_jj_manifest(path) -> dict:
    """Return the manifest at path (the value codeteam_manifest_path gives) as a dict; one that cannot be read or
    parsed raises JjError naming it."""
    try:
        return reader.loads(host.Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, reader.TOMLDecodeError) as error:
        raise host.JjError(f"cannot read the manifest CODETEAM_MANIFEST={path}: {error}") from error
