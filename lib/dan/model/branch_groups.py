"""The branches outside the rule, split into the groups the patrol reports."""

BACKUP_PREFIX = "refs/backup/"


def branch_groups(local: list[str], remote: list[str], unmirrored: list[str], *, lane_prefix: str,
                  integration: str) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    """(local, heads, unmirrored, backup, legacy). The integration branch and its backup copy are left out of local
    and remote; unmirrored is passed through unchanged."""
    mirrors = BACKUP_PREFIX + lane_prefix
    integration_names = (integration, BACKUP_PREFIX + integration)
    local = [b for b in local if b not in integration_names]
    remote = [b for b in remote if b not in integration_names]
    legacy = [b for b in remote if b.startswith(mirrors)]
    backup = [b for b in remote if b.startswith(BACKUP_PREFIX) and not b.startswith(mirrors)]
    heads = [b for b in remote if not b.startswith(BACKUP_PREFIX)]
    return local, heads, unmirrored, backup, legacy
