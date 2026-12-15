from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from dan.model.errors import TextError
from dan.paths.landing import PUBLISHED_FILE

from .resources import Resources


class Published(Resources):
    def published_times(self, t, zone: str | None = None) -> dict[str, datetime]:
        """{name: when it was first published} for every str name in the wos list of the published log's rows
        (read_published_rows, with zone as there): the earliest "time" of the rows naming it. A row whose time is missing,
        not a str, not an ISO time or naive (no UTC offset) names nothing, as does a row whose wos is not a list."""
        times: dict[str, datetime] = {}
        for row in self.read_published_rows(t, zone):
            wos, when = row.get("wos"), row.get("time")
            if not isinstance(wos, list) or not isinstance(when, str):
                continue
            try:
                when = datetime.fromisoformat(when)
            except ValueError:
                continue
            if when.utcoffset() is None:
                continue
            for name in wos:
                if isinstance(name, str) and (name not in times or when < times[name]):
                    times[name] = when
        return times

    def published_wos(self, t, zone: str | None = None) -> frozenset[str]:
        """Every name in the wos list of the rows of the team's published log (read_published_rows), for v55_wo_finished
        and v55_req_finished. With zone None every row counts; with a zone, only rows whose own zone field equals it
        count, so a row with no zone or another zone names nothing. No root, or a log that is missing or cannot be read,
        names nothing; so does a line that is not valid JSON (nesting too deep to parse included), not a dict, or whose
        wos is missing or not a list, while the other lines still count. Only str entries count."""
        return frozenset(
            name
            for row in self.read_published_rows(t, zone)
            if isinstance(wos := row.get("wos"), list)
            for name in wos
            if isinstance(name, str)
        )

    def read_published_rows(self, t, zone: str | None = None) -> list[dict]:
        """The dict rows of the team's published log (<root>/land/PUBLISHED_FILE), in file order, for published_wos and
        published_times. With zone None every row counts; with a zone, only rows whose own zone field equals it. No root,
        or a log that is missing or cannot be read, gives []; a line that is not valid JSON (nesting too deep to parse
        included) or not a dict is skipped, while the other lines still count."""
        root = getattr(t, "root", None)
        if not root:
            return []
        try:
            text = self.ports.files.read_text(Path(root) / "land" / PUBLISHED_FILE)
        except (OSError, UnicodeDecodeError, TextError):
            return []
        rows = []
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(row, dict) and (zone is None or row.get("zone") == zone):
                rows.append(row)
        return rows

    def v55_req_finished(self, t):
        """finished(ref) for branch_leftovers, drop_request_branches, sweep_closed_requests and sweep_landed_branches
        under [land] v55: whether the request a req/<zone>/rwt-<request> ref names
        is finished. zone is everything between req/ and the last /, request the last part without its rwt- prefix. A
        live record <root>/land/wo/<request>.json or the request's folder <root>/wo/<zone>/<request> -> not finished;
        otherwise finished exactly when request is one of the names in the wos of a published row of the ref's zone
        (published_wos with that zone, read once per zone per call of this function). A retired record alone finishes
        nothing; a team with no root finishes nothing."""
        root = getattr(t, "root", None)
        if not root:
            return lambda ref: False
        root = Path(root)
        published: dict[str, frozenset[str]] = {}

        def finished(ref):
            zone, _, last = ref.removeprefix("req/").rpartition("/")
            request = last.removeprefix("rwt-")
            if self.ports.files.exists(root / "land" / "wo" / f"{request}.json") or self.ports.files.exists(
                root / "wo" / zone / request
            ):
                return False
            if zone not in published:
                published[zone] = self.published_wos(t, zone)
            return request in published[zone]

        return finished

    def v55_wo_finished(self, t):
        """finished(ref) for branch_leftovers under [land] v55: whether the work order a wo ref names (its last path part)
        is finished by the landing tool's records of it, never by git. In order: a live record <root>/land/wo/<wo>.json
        -> not finished; a truthy "held" on <wo>.landed.json or <wo>.retired.json -> not finished; a landed or retired
        record that exists but cannot be read, is not valid JSON or does not hold a dict -> not finished: a record we
        cannot read keeps the branch. Otherwise it is finished when its name is exactly one of the names in a published
        row's wos (published_wos, read once per call of this function), or when its retired record (written by wo-retire
        and by retire_request's callers: folder-remove, join, zit) says its work joined onto its zone: a retired record
        with no "joined" key and removed_by "abandoned" or "folder-remove" was given up, its work never joined onto its
        zone, and finishes nothing; else (landed only, no record, or a team with no root) not finished. Gaps: a work
        order whose commits went out under its feature's name (v5.4's accept path, `Request: <feature>`, which the code
        does not gate under v5.5) is not matched; a feature or fixes tag on a work order's record (tag_wo, set by land
        and wo-tag) finishes nothing; a published row with no wos key or an empty list finishes nothing; an unreadable
        published file or line finishes nothing; a kept gone-workspace folder's retired record (retire_gone_workspace:
        retired_reason, no removed_by) and wo-retire's record carry no marker, so they finish even when given up."""
        root = getattr(t, "root", None)
        if not root:
            return lambda ref: False
        records = Path(root) / "land" / "wo"
        published = self.published_wos(t)

        def readable(p):
            """The record at p as a dict, or None when it cannot be read, is not valid JSON or is not a dict."""
            try:
                r = self.load_json(p, None)
            except (OSError, ValueError):
                return None
            return r if isinstance(r, dict) else None

        def given_up(r):
            """Whether retired record r was given up: no "joined" key, and removed by finish_ended_folders (abandoned: no
            own commits, no changes) or by folder-remove."""
            return "joined" not in r and r.get("removed_by") in ("abandoned", "folder-remove")

        def finished(ref):
            wo = ref.rsplit("/", 1)[-1]
            live, landed, retired = (records / f"{wo}{s}" for s in (".json", ".landed.json", ".retired.json"))
            if self.ports.files.exists(live):
                return False
            read = {p: readable(p) for p in (landed, retired) if self.ports.files.exists(p)}
            if any(r is None or r.get("held") for r in read.values()):
                return False
            return wo in published or (retired in read and not given_up(read[retired]))

        return finished
