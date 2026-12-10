from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def seam_ccwuji_setup(t) -> str:
    """A seam for new-team.md step 10a's ccwuji setup: it returns the line init prints after "still to run: " and
    runs nothing. Land's ensure_ccwuji_repo runs on the team's first wo-cut because land has no eager init entry on
    main yet; init calls that entry in a follow-up."""
    return (f"ccwuji setup (land's ensure_ccwuji_repo): it runs on the team's first {host.land_cmd(t)} wo-cut; "
            "land has no eager entry yet")
