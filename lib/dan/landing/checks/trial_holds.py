from dan.landing.landing.held_out import held_out
from dan.landing.landing.send_back import send_back
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


class TrialHolds:
    def __init__(self, ports: LandingPorts, team: LandingTeam, members: list[dict]) -> None:
        self._members = members
        self._held, self._back = held_out(ports, team, members, ())
        self._excluded = self._held | self._back.keys()
        self.eligible = [member for member in members if member["change_id"] not in self._excluded]

    def send_partners_back(self, ports: LandingPorts, team: LandingTeam) -> None:
        for member in self._members:
            cid = member["change_id"]
            if cid not in self._back:
                continue
            send_back(ports, team, member, self._members, {}, self._back, self._held)
            ports.emit(f"returned {cid}: with its partner {', '.join(self._back[cid])}; back to zone/{member['zone']}")

    def skipped_run(self, out: list[str]) -> str | None:
        if self._excluded.isdisjoint(out):
            return None
        causes = set(out)
        for cid in out:
            causes.update(self._back.get(cid, ()))
        held = self._held & causes
        ids = [member["change_id"] for member in self._members if member["change_id"] in held]
        return f"without {', '.join(out)}: held {', '.join(ids)}"
