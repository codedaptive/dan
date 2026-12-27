"""Session evidence in memory. Activity is sampled once per round just like the session library."""
from dan.model.patrol import BranchLeftovers, LaneStates
from dan.paths.lead_trees import lead_trees
from dan.policy.ledger import lead_ids, split_rows, stage_waits, tree_tokens
from dan.policy.stage_lead_tokens import stage_lead_tokens
from dan.timefmt.epoch import iso_epoch


class FakeLedger:
    def __init__(self, files):
        self.files = files
        self.rows: dict[str, list[list[str]]] = {}
        # The same agent id can describe different work after a coordinator restart.
        self.helpers: dict[tuple[str, str], tuple[str, str, str]] = {}
        self.orders: dict[tuple[str, str], float] = {}
        self.directories = {}
        self.waiting = {}
        self.paths = {}
        self.held = set()
        self.occupied = set()
        self.activity = {}
        self.local, self.remote, self.unmirrored = [], [], []
        self.begin_round()

    def patrol_team(self, team):
        return team.t

    def begin_round(self):
        self._sample = None

    def lane_states(self, team, lane, record, now, transcript: str) -> LaneStates:
        rows = self.rows.get(lane, [])
        waits = self.awaited(team, lane)

        def evidence():
            for name, stage, tokens in rows:
                if stage_waits(stage, waits):
                    continue
                ids = tree_tokens(tokens)
                trees = self.lead_paths(team, lane, ids)
                if any(self.landing_holds(team, tree) for tree in trees):
                    continue
                staged = stage_lead_tokens(stage)
                leads = [(agent, *self.helpers.get((str(transcript), agent), ("not found", "", "")))
                         for agent in lead_ids(ids + staged)]
                if staged and not trees and not any(token.strip().startswith("agent-") for token in ids):
                    leads = [lead for lead in leads if lead[1] != "not found"]
                written = self.orders.get((lane, name))
                yield name, leads, bool(trees), (now - written) / 60 if written is not None else None

        return split_rows(rows, evidence(), now, iso_epoch=iso_epoch)

    def has_rows(self, team, lane, record, now, transcript):
        return bool(self.rows.get(lane))

    def lead_paths(self, team, lane, ids):
        out = []
        for token in ids:
            if (lane, token) in self.paths:
                out.append(self.paths[lane, token])
                continue
            folder = team.root / "wo" / lane
            directory = team.lane_dir(lane) if hasattr(team, "lane_dir") else self.ledger_dir(team, lane, {})
            for path in lead_trees(token, directory, folder, getattr(team, "repo", None)):
                if self.files.exists(path) and self.files.info(path).is_dir:
                    out.append(path)
                    break
        return out

    def landing_holds(self, team, path):
        return path in self.held

    def awaited(self, team, lane):
        return self.waiting.get(lane, set())

    def ledger_dir(self, team, lane, record):
        return self.directories.get(lane, team.root / "workcrews" / lane)

    def someone_inside(self, path):
        if self._sample is None:
            self._sample = self.occupied.copy()
        return any(p == path or path in p.parents for p in self._sample)

    def last_activity(self, path):
        return self.activity.get(path, 0.0)

    def branch_leftovers(self, team, snapshot) -> BranchLeftovers:
        return BranchLeftovers(self.local, self.remote, self.unmirrored)
