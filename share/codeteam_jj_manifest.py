"""codeteam_jj_manifest: read a team manifest, for codeteam_jj.codeteam_jj_manifest and team_jj_config."""

import tomllib

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def codeteam_jj_manifest(path) -> dict:
    """Return the manifest at path (the value codeteam_manifest_path gives) as a dict; one that cannot be read or
    parsed raises JjError naming it."""
    try:
        return tomllib.loads(host.Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise host.JjError(f"cannot read the manifest CODETEAM_MANIFEST={path}: {error}") from error
