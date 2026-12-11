from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_live_records(team: Team, zones: set[str], held: bool = False) -> list[dict]:
    """The live request records in the zones: each record under wo/*.json, but the landed and retired ones, that has a
    "workspace" and is not joined, nor held unless held is True (the release takes held ones too). A record that
    vanishes or is torn as it is read (joined or retired since the glob, or being written) is skipped."""
    records = [_read_record(f) for f in sorted((team.dir / "wo").glob("*.json"))
               if not f.name.endswith((".landed.json", ".retired.json"))]
    return [rec for rec in records if rec is not None and rec.get("zone") in zones and "workspace" in rec
            and not rec.get("joined") and (held or not rec.get("held"))]


def _read_record(f: Path) -> dict | None:
    """The request record at f, or None when it is gone (joined or retired since the glob) or torn (being written)."""
    try:
        return host.json.loads(f.read_text())
    except (FileNotFoundError, ValueError):
        return None
