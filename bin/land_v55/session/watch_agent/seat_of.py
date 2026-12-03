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


def seat_of(session_id: str) -> dict | None:
    """The loop's seat whose recorded session is session_id, read (never written) from each team's
    team/v2/state.json, or None. A dict: key, label (its herdr agent name), others (the labels of the team's other
    seats with a session), product, herdr_session and team (the team folder). The loop has no reader for this yet;
    when it exposes one, that replaces this file."""
    for product, root, herdr_session in _teams():
        try:
            state = json.loads((root / "team" / "v2" / "state.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(state, dict):
            continue
        seats = {key: record for key, record in state.items() if isinstance(record, dict) and record.get("sid")}
        key = next((key for key, record in seats.items() if record["sid"] == session_id), None)
        if key is None:
            continue
        name = host.loop_module("team").agent_name
        return {"key": key, "label": name(product, key), "others": [name(product, k) for k in seats if k != key],
                "product": product, "herdr_session": herdr_session, "team": root / "team"}
    return None
