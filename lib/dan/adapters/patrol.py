"""Translate the session library's ledger, activity cache and branch audit into patrol evidence."""
from dan.model.branch_groups import BACKUP_PREFIX
from dan.model.patrol import BranchLeftovers, LaneStates


class _SessionPatrolTeam:
    backup_prefix = BACKUP_PREFIX

    def __init__(self, team):
        self._team = team
        self.integration_branch = team.integration

    def __getattr__(self, name):
        return getattr(self._team, name)


class SessionLedger:
    def __init__(self, runtime):
        self.runtime = runtime

    def patrol_team(self, team):
        return _SessionPatrolTeam(team.ports.seats.session)

    def begin_round(self):
        # The session library caches one lsof listing per process. A loop lives for days.
        self.runtime._CWDS = None

    def lane_states(self, team, lane, record, now, transcript: str) -> LaneStates:
        return LaneStates(*self.runtime.lane_states(team, lane, record, now, transcript))

    def has_rows(self, team, lane, record, now, transcript):
        return bool(self.runtime.lane_work(team, lane, record, now, transcript)[0])

    def lead_paths(self, team, lane, ids):
        return self.runtime._lead_paths(team, lane, ids)

    def landing_holds(self, team, path):
        return self.runtime._landing_holds(team, path)

    def awaited(self, team, lane):
        return self.runtime.awaited(team, lane)

    def ledger_dir(self, team, lane, record):
        return self.runtime.lane_ledger_dir(team, lane, record)

    def someone_inside(self, path):
        return self.runtime._someone_inside(path)

    def last_activity(self, path):
        return self.runtime._last_activity(path)

    def branch_leftovers(self, team, snapshot) -> BranchLeftovers:
        return BranchLeftovers(*self.runtime.branch_leftovers(team, snapshot)[:3])
