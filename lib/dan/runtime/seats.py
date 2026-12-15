from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from dan.manifest import reader

from .resources import Resources

# The records are SPEC-api-retry-wait §4.4's (Dead); the confirmation is runtime's own: a seat must read absent on
# answered herdr reads this many seconds apart before its session counts as ended (unless the seat has started since
# under a newer session, which needs no read), so one read never ends a session; a read that lists none of the team's
# other seats is not an answered read (_absence).
GRACE_S = 60


# The first answered absence of each session, kept by runtime under the team folder; the loop's files are never written.
# Each judgement (the clock, the herdr read, and the sidecar's read, change and write) runs under an flock on
# <SIDECAR>.lock beside it, so a writer working from a stale read (watch-agents and the patrol judge the same session)
# cannot restore a first absence another has cleared.
SIDECAR = "watch-agent-absent.json"


class Seats(Resources):
    def herdr_of(self, herdr_session: str):
        """The loop's herdr client for one herdr session (a team manifest's [v2] herdr_session)."""
        return self.ports.open_panes(herdr_session)

    def _teams(self):
        """(product, root, herdr session) of each team manifest under the codeteam home's teams/ that parses. The home is
        $CODETEAM_HOME, else the supplied checkout, whose teams/
        are the manifests of the teams it runs."""
        home = (
            self.expand(Path(self.ports.env["CODETEAM_HOME"]))
            if self.ports.env.get("CODETEAM_HOME")
            else self.ports.checkout
        )
        for manifest in sorted(self.ports.files.glob(home / "teams", "*.toml")):
            try:
                m = reader.loads(self.ports.files.read_text(manifest))
            except (OSError, reader.TOMLDecodeError):
                continue
            product = m.get("product") or manifest.stem
            # v1's default (Team.root), so a manifest without worktree_root is found.
            root = self.expand(Path(reader.session_root({**m, "product": product})))
            yield product, root, (m.get("v2") or {}).get("herdr_session") or "codeteam"

    @staticmethod
    def _earlier(record, session_id):
        """The {"sid", "ended_at"} entry of record's earlier_sids whose sid is session_id, or None; a non-list
        earlier_sids and non-dict entries match nothing."""
        earlier = record.get("earlier_sids")
        if not isinstance(earlier, list):
            return None
        return next((e for e in earlier if isinstance(e, dict) and e.get("sid") == session_id), None)

    def seat_of(self, session_id: str) -> dict | None:
        """The loop's seat whose current or earlier session is session_id, read (never written) from each team's
        team/v2/state.json, or None. It finds the seat the way v2/codeteam2/helpers/seat_of_sid.py does, by the record's
        sid or an entry of its earlier_sids; unlike it, a current match within a team wins over an earlier one. Runtime
        keeps its own reader because the loop's returns only (state path, key), without the label, others, product or
        herdr session this needs. A dict: key, label (its herdr agent name), others (the labels of the team's other seats
        with a session), product, herdr_session, team (the team folder), newer (the seat's current session when
        session_id is an earlier one, else None) and ended_at (that earlier entry's ended_at, else None)."""
        for product, root, herdr_session in self._teams():
            try:
                state = json.loads(self.ports.files.read_text(root / "team" / "v2" / "state.json"))
            except (OSError, ValueError):
                continue
            if not isinstance(state, dict):
                continue
            seats = {key: record for key, record in state.items() if isinstance(record, dict) and record.get("sid")}
            key = next((key for key, record in seats.items() if record["sid"] == session_id), None)
            entry = None
            if key is None:
                key, entry = next(
                    ((key, e) for key, record in seats.items() if (e := self._earlier(record, session_id))),
                    (None, None),
                )
            if key is None:
                continue
            name = self.ports.agent_name
            return {
                "key": key,
                "label": name(product, key),
                "others": [name(product, k) for k in seats if k != key],
                "product": product,
                "herdr_session": herdr_session,
                "team": root / "team",
                "newer": seats[key]["sid"] if entry else None,
                "ended_at": entry.get("ended_at") if entry else None,
            }
        return None

    def _absence(self, h, seat):
        """What one herdr read says of the seat: "pane closed", "absent from herdr", "" when it is live, or None when herdr
        did not answer (server down or failing, no workspace, or no pane of the team's other seats listed)."""
        from dan.model import errors as herdr

        try:
            if not h.server_running():
                return None
            team = SimpleNamespace(herdr=h, team=SimpleNamespace(product=seat["product"]))

            ws = self.ports.workspace(team, create=False)
            panes = h.panes(ws) if ws else []
            if not {pane.get("label") for pane in panes} & set(seat["others"]):
                return None
            pane = next((pane for pane in panes if pane.get("label") == seat["label"]), None)
            if pane is None:
                return "pane closed"
            if "agent_status" in pane and "agent" not in pane:
                return "absent from herdr"
            try:
                h.agent_get(pane["pane_id"])
            except herdr.HerdrError as e:
                if e.code != "agent_not_found":
                    raise
                return "absent from herdr"
            return ""
        except (self.ports.timeout_error, herdr.HerdrError, OSError):
            return None

    def _write(self, path, firsts):
        # Called with the sidecar's lock held. A temp name per process, as the loop's Team._write_state names its own, so
        # two processes' staged files cannot collide.
        tmp = path.with_name(f"{path.name}.{self.ports.pid()}.tmp")
        self.ports.files.write_text(tmp, json.dumps(firsts))
        self.ports.files.move_atomic(tmp, path)

    def session_ended(self, session_id: str, now: float | None = None) -> str | None:
        """Why the session session_id has ended, read from the loop's records (never a transcript), or None: its seat has
        started since under a newer session (session_id is among the seat's earlier sessions; no herdr read, no grace),
        or its seat's pane closed, or the seat is absent from herdr, on answered reads at least GRACE_S apart. A session
        no team's state records, or a read herdr did not answer, gives None and leaves the kept first absence as it is; a
        live seat clears it."""
        seat = self.seat_of(session_id)
        if seat is None:
            return None
        if seat["newer"]:
            ended = seat["ended_at"]
            at = (
                f" (at {datetime.fromtimestamp(ended, timezone.utc).isoformat(timespec='seconds')})"
                if isinstance(ended, (int, float))
                else ""
            )
            return f"session ended: seat {seat['key']} started since under session {seat['newer']}{at}"
        path = seat["team"] / SIDECAR
        with self.locked(path.with_name(f"{path.name}.lock")):
            now = self.ports.clock.now() if now is None else now
            absent = self._absence(self.herdr_of(seat["herdr_session"]), seat)
            if absent is None:
                return None
            try:
                firsts = json.loads(self.ports.files.read_text(path))
            except (OSError, ValueError):
                firsts = {}
            if not absent:
                if firsts.pop(session_id, None) is not None:
                    self._write(path, firsts)
                return None
            if session_id not in firsts:
                firsts[session_id] = now
                self._write(path, firsts)
            first = firsts[session_id]
        if now - first < GRACE_S:
            return None
        since = datetime.fromtimestamp(first, timezone.utc).isoformat(timespec="seconds")
        where = "'s pane closed" if absent == "pane closed" else " absent from herdr"
        return f"session ended: seat {seat['key']}{where} (on answered herdr reads since {since})"
