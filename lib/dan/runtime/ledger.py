from __future__ import annotations

from pathlib import Path

from dan.paths.lead_trees import lead_trees
from dan.policy.joined import joined
from dan.policy.stage_lead_tokens import stage_lead_tokens
from dan.policy.ledger import (
    has_live_lead,
    lead_ids,
    parse_rows,
    split_rows,
    stage_waits,
    tree_tokens,
)
from dan.runtime.api_resume.activity import _activity_read
from dan.timefmt.epoch import iso_epoch

from .resources import Resources
from dan.ports.files import is_file


class Ledger(Resources):
    def _landing_holds(self, t, tree: Path) -> bool:
        """Whether the landing tool holds the work order this tree belongs to, so no lead is at work in it: queued for
        landing, held, joined, landed or retired, or sent back by a landing conflict (<wo>.bounce.txt) with nothing done
        in the tree since. A request sent back whose tree's activity cannot be read stays held."""
        if not getattr(t, "root", None):
            return False
        d = Path(t.root) / "land" / "wo"
        wo = tree.name
        if self.ports.files.exists(d / f"{wo}.landed.json") or self.ports.files.exists(d / f"{wo}.retired.json"):
            return True
        rec = self.load_json(d / f"{wo}.json", None)
        if not isinstance(rec, dict):
            return False
        if rec.get("queued") or rec.get("held") or joined(rec):
            return True
        try:
            bounced = self.ports.files.info(d / f"{wo}.bounce.txt").mtime
            activity = _activity_read(self.ports, tree)
        except OSError:
            return False
        return activity is None or bounced >= activity

    def _lead_paths(self, t, n, ids):
        """Worktree paths for the lead ids on a ledger row: a path as written; else lane requests/, then (branch flow v5)
        the lane's work order trees under <root>/wo/<lane>/ by the id as written or as agent-<id>, then the store. A row
        staged with a work order's name or agent id, not its tree's full path, counts its lead (Orc-Aimodel #4472:
        patrol called aimodel research SERIAL, '0 lead running', while two leads were live in their work order trees; the
        rows still read 'queued · -', and a row staged with only the agent id would have found no tree either)."""
        out = []
        wo_root = Path(t.root) / "wo" / n if getattr(t, "root", None) else None
        for raw in ids:
            for cand in lead_trees(raw, t.lane_dir(n), wo_root, t.repo):
                if self.ports.files.is_dir(cand):
                    out.append(cand)
                    break
        return out

    def _order_age_min(self, t, n, name, now):
        """Minutes since lane n's work order `name` was last written, or None when it is missing or unreadable."""
        try:
            return (now - self.ports.files.info(t.ledger(n) / "orders" / f"{name}.md").mtime) / 60
        except OSError:
            return None

    def _row_waits(self, t, n, row, waits) -> bool:
        """Whether the patrol skips a ledger row (name, stage, trees) before judging its leads, on every team: a queued
        row; a row with an awaited feature (waits) as a [A-Za-z0-9._-]+ stage token; a row whose stage starts with a
        WAIT_STAGE word ('waits for' among them), or whose work order the landing tool holds (_landing_holds) on one of
        its trees."""
        _, stage, wts = row
        return stage_waits(stage, waits) or any(
            self._landing_holds(t, x) for x in self._lead_paths(t, n, tree_tokens(wts))
        )

    def lane_states(self, t, n, r, now, session=None):
        """The lane's ledger rows, split: (rows, active, dead, parked, queued, states). states maps each row's name to its
        lead_states list, for every row _row_waits does not skip; the patrol names each lead from it.

        Skipped, in none of active, dead or parked: a row _row_waits names (queued, which only queued holds; an awaited
        feature as a stage token, judged as below once push-up clears it; a 'waits for' stage or any other WAIT_STAGE
        stage; a work order the landing tool holds), on every team.

        The rest are judged by their leads' records, read from the helpers of session (the coordinator's transcript as it
        runs now; None reads it from the registry lazily, only once a judged row names an agent- lead), never by a quiet
        tree or the processes in it: only a record of its end shows a lead dead (SPEC-api-retry-wait §4.4, §4.6). A lead
        in the retry wait, blocked, quiet or not found makes the row active; a lead only the stage names (stage_lead_tokens),
        on a row with no agent- tree token and no tree, counts only when found. Else a dead lead makes it dead at any age
        while its tree exists (the work there is resumed or closed, and the patrol's DEAD LEAD line names it every round
        until then); with no tree it is parked once the newest dead lead's last entry is a day or more old (nothing is
        left to resume). Leads that all handed back
        leave it in no list (the patrol names the return). A row with no lead token but a tree is active. A row with
        neither is active while its order is under a day old, else parked."""
        led = self.lane_ledger_dir(t, n, r) / ".ledger.md"
        rows = parse_rows(self.ports.files.read_text(led, errors="ignore")) if self.ports.files.exists(led) else []
        lane = split_rows(rows, self._evidence(t, n, rows, now, session), now, iso_epoch=iso_epoch)
        return lane.rows, lane.active, lane.dead, lane.parked, lane.queued, lane.states

    def _evidence(self, t, n, rows, now, session):
        unread = session is None
        waits = self.awaited(t, n)
        for name, stage, wts in rows:
            if self._row_waits(t, n, (name, stage, wts), waits):
                continue
            trees, staged = wts.split(","), stage_lead_tokens(stage)
            if unread and any(x.strip().startswith("agent-") for x in trees + staged):
                session, unread = self.load_json(self.registry_file(t), {}).get(n, {}).get("transcript"), False
            leads = self.lead_states(trees + staged, session)
            stage_only = not any(x.strip().startswith("agent-") for x in trees)
            if staged and stage_only and not self._lead_paths(t, n, tree_tokens(wts)):
                leads = [lead for lead in leads if lead[1] != "not found"]
            tree = not has_live_lead(leads) and self._lead_paths(t, n, tree_tokens(wts))
            age = self._order_age_min(t, n, name, now) if not leads and not tree else None
            yield name, leads, bool(tree), age

    def lane_work(self, t, n, r, now, session=None):
        """The lane's ledger rows, split: (rows, active, dead, parked, queued), as lane_states judges them from the leads of
        session (the coordinator's transcript; None reads it from the registry, lazily). done_quiet_min uses the
        classifications. The v2 ledger checks whether any rows exist. Both patrols use lane_states directly for the lead states."""
        return self.lane_states(t, n, r, now, session)[:5]

    def lead_states(self, ids: list[str], session) -> list[tuple[str, str, str, str]]:
        """(id, kind, what, since) for each lead a ledger row's tree field or stage (stage_lead_tokens) names as agent-<id>. The lead is looked for only
        among the helpers of the coordinator's session as it runs now (SPEC-api-retry-wait §4.6): its transcript is
        subagents/agent-<id>.jsonl in the folder named like session without its .jsonl.
        Found, it is read by watch-agent's helper_state (§4.4): kind is "handed
        back", "retry wait", "blocked", "quiet" or "dead" (dead includes its session having ended), and what is one line.
        Not found (no session, or no such transcript in it): (id, "not found", "", ""); a lead not found is never dead,
        since nothing records its end."""
        states = []
        for agent in lead_ids(ids):
            transcript = Path(session).with_suffix("") / "subagents" / f"agent-{agent}.jsonl" if session else None
            if transcript is None or not is_file(self.ports.files, transcript):
                states.append((agent, "not found", "", ""))
                continue
            kind, what, since = self.helper_state(transcript)
            states.append((agent, kind, " ".join(what.split()), since))
        return states
