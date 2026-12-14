host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

import json
import os
import tomllib
from pathlib import Path


def _teams():
    """(product, root, herdr session) of each team manifest under the codeteam home's teams/ that parses. The home is
    $CODETEAM_HOME, else the checkout holding this file (bin/land_v55/session/watch_agent/ under it), whose teams/
    are the manifests of the teams it runs."""
    home = (Path(os.environ["CODETEAM_HOME"]).expanduser() if os.environ.get("CODETEAM_HOME")
            else Path(__file__).resolve().parents[4])
    for manifest in sorted((home / "teams").glob("*.toml")):
        try:
            m = tomllib.loads(manifest.read_text())
        except (OSError, tomllib.TOMLDecodeError):
            continue
        product = m.get("product") or manifest.stem
        # v1's default (land_v55/session/manifest/Team.py: Team.root), so a manifest without worktree_root is found.
        root = Path(m.get("worktree_root", f"~/devlop/{product}-team")).expanduser()
        yield product, root, (m.get("v2") or {}).get("herdr_session") or "codeteam"


def _earlier(record, session_id):
    """The {"sid", "ended_at"} entry of record's earlier_sids whose sid is session_id, or None; a non-list
    earlier_sids and non-dict entries match nothing."""
    earlier = record.get("earlier_sids")
    if not isinstance(earlier, list):
        return None
    return next((e for e in earlier if isinstance(e, dict) and e.get("sid") == session_id), None)


def seat_of(session_id: str) -> dict | None:
    """The loop's seat whose current or earlier session is session_id, read (never written) from each team's
    team/v2/state.json, or None. It finds the seat the way v2/codeteam2/helpers/seat_of_sid.py does, by the record's
    sid or an entry of its earlier_sids; unlike it, a current match within a team wins over an earlier one. Runtime
    keeps its own reader because the loop's returns only (state path, key), without the label, others, product or
    herdr session this needs. A dict: key, label (its herdr agent name), others (the labels of the team's other seats
    with a session), product, herdr_session, team (the team folder), newer (the seat's current session when
    session_id is an earlier one, else None) and ended_at (that earlier entry's ended_at, else None)."""
    for product, root, herdr_session in _teams():
        try:
            state = json.loads((root / "team" / "v2" / "state.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(state, dict):
            continue
        seats = {key: record for key, record in state.items() if isinstance(record, dict) and record.get("sid")}
        key = next((key for key, record in seats.items() if record["sid"] == session_id), None)
        entry = None
        if key is None:
            key, entry = next(((key, e) for key, record in seats.items() if (e := _earlier(record, session_id))),
                              (None, None))
        if key is None:
            continue
        from dan.team.agent_name import agent_name as name
        return {"key": key, "label": name(product, key), "others": [name(product, k) for k in seats if k != key],
                "product": product, "herdr_session": herdr_session, "team": root / "team",
                "newer": seats[key]["sid"] if entry else None, "ended_at": entry.get("ended_at") if entry else None}
    return None
