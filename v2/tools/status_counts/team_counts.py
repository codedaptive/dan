"""One team's counts over a window: Orc<->Designer messages from the store and the channel logs, and per main
session its lead traffic, its own tokens and its subagents' tokens by agent type. Opens every source read-only."""
from datetime import datetime, timezone, tzinfo
from pathlib import Path
import sqlite3
import tomllib

from status_counts.lead_traffic import lead_traffic
from status_counts.log_messages import log_messages
from status_counts.manifest_roles import manifest_roles
from status_counts.project_folder import project_folder
from status_counts.read_records import read_records
from status_counts.session_name import session_name
from status_counts.store_messages import store_messages
from status_counts.team_transcripts import team_transcripts
from status_counts.usage_totals import usage_totals
from status_counts.when import when

_TOKEN_KEYS = ("input", "output", "cache_read", "cache_write", "calls")


def team_counts(team: str, team_root: Path, manifest: Path, projects_root: Path,
                start: datetime, end: datetime, local_tz: tzinfo, home: Path) -> dict:
    config = tomllib.loads(manifest.read_text())
    orc, designer, log_paths = manifest_roles(config, team_root)
    sources = [str(manifest)]
    transcripts = team_transcripts(projects_root, team, config["repo"], start.timestamp(), home=home,
                                   homes=[Path(seat["home"]) for seat in [*config.get("assistants", []),
                                                                          *config.get("lanes", [])]
                                          if "home" in seat])
    lead_ids = {agent["agent_id"] for entry in transcripts for agent in entry["subagents"]
                if agent["agent_type"] == "request-lead"}
    team_prefix = project_folder(str(home / "devlop" / f"team-{team}")) + "-"
    # Dict values are built in order, so sources lists the manifest, the store, the log files, then the transcripts.
    return {
        "window": [start, end], "sources": sources, "orc": sorted(orc), "designer": sorted(designer),
        "messages": {
            "store": _store_counts(team_root / "team" / "v2" / "messages.db", start, end, orc, designer, sources),
            "logs": log_messages([line for path in log_paths if path.is_file() for line in _read_lines(path, sources)],
                                 start, end, local_tz, orc, designer),
        },
        "sessions": [session for session in (_session(entry, start, end, lead_ids, team_prefix, sources)
                                             for entry in transcripts) if session is not None],
    }


def _store_counts(db: Path, start: datetime, end: datetime, orc: set[str], designer: set[str],
                  sources: list[str]) -> dict:
    if not db.is_file():
        return store_messages([], start, end, orc, designer)
    sources.append(str(db))
    connection = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return store_messages([{"ts": ts, "sender": sender, "target": target, "kind": kind}
                               for ts, sender, target, kind
                               in connection.execute("SELECT ts, sender, target, kind FROM messages").fetchall()],
                              start, end, orc, designer)
    finally:
        connection.close()


def _read_lines(path: Path, sources: list[str]) -> list[str]:
    sources.append(str(path))
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def _session(entry: dict, start: datetime, end: datetime, lead_ids: set[str], team_prefix: str,
             sources: list[str]) -> dict | None:
    records = _records(entry["path"], sources)
    subagents: dict[str, dict] = {}
    for agent in entry["subagents"]:
        agent_records = _records(agent["path"], sources)
        if not _any_in_window(agent_records, start, end):
            continue
        total = subagents.setdefault(agent["agent_type"], {"count": 0, "tokens": dict.fromkeys(_TOKEN_KEYS, 0)})
        total["count"] += 1
        tokens = usage_totals(agent_records, start, end)
        total["tokens"] = {key: total["tokens"][key] + tokens[key] for key in _TOKEN_KEYS}
    # A coordinator that starts a background lead and ends its turn writes nothing while the lead works, so a
    # session is kept when its subagents were active even if its own transcript was quiet.
    if not subagents and not _any_in_window(records, start, end):
        return None
    return {
        "label": f"{session_name(records) or Path(entry['folder']).name.removeprefix(team_prefix)} "
                 f"{entry['session_id'][:8]}", "path": str(entry["path"]),
        "lead": lead_traffic(records, start, end, lead_ids),
        "tokens": usage_totals(records, start, end), "subagents": subagents,
    }


def _records(path: Path, sources: list[str]) -> list[dict]:
    sources.append(str(path))
    return list(read_records(path))


def _any_in_window(records: list[dict], start: datetime, end: datetime) -> bool:
    for record in records:
        moment = when(record.get("timestamp"), timezone.utc)
        if moment is not None and start <= moment < end:
            return True
    return False
