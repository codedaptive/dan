"""Whether the session's team is a ccjin team (jin_team)."""
from collections.abc import Mapping

from dan.manifest.reader import uses_jin
from dan.zone.configured_manifest import configured_manifest


def jin_team(environ: Mapping[str, str], *, ports) -> bool:
    """True when CODETEAM_MANIFEST names a readable TOML manifest (configured_manifest) whose `[land] root_files` lists
    "jin.toml": the marker of a team whose checks run under ccjin, the list land's carry_receipts reads. The team's
    manifest decides, not a jin.toml on disk, so a folder holding one for some other reason keeps the test records. No
    CODETEAM_MANIFEST, a manifest that cannot be read or parsed (configured_manifest reports it once on stderr), or no such
    entry: False. On a ccjin team zone-tool test, test-one, job submit, test-status, covered and commit-record read
    ccjin's answers in place of the test records."""
    return uses_jin(configured_manifest(environ, ports=ports) or {})
