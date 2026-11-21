from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_orc_bullets(t) -> str:
    """The orchestrator's landing bullets for a landing team: the lab's when it is a landing lab, else the standard."""
    return (host.LAB_LAND_ORC_BULLETS if host.lab_lands(t) else host.LAND_ORC_BULLETS).format(
        land=f"codeteam-land {t.manifest}", base=t.base)
