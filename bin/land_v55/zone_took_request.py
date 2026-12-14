from __future__ import annotations

host: object


def zone_took_request(tree: str, bookmark: str, zone_before: str, tip: str) -> bool:
    """A joined answer stands if the zone moved or already contains the pre-join request tip."""
    after = host.git(tree, "rev-parse", bookmark).stdout.strip()
    return (after != zone_before or tip == after or
            host.git(tree, "merge-base", "--is-ancestor", tip, after, check=False).returncode == 0)
