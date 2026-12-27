from contextlib import nullcontext

from dan.landing.folders.wuji_partners import wuji_partners
from dan.model.history import JoinResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def join_with_partners(ports: LandingPorts, team: Team, rec: dict, partners: list[str]) -> tuple[JoinResult, list[dict]]:
    tree = rec["tree"]
    rows = wuji_partners(ports, tree) if partners else []
    answer = ports.history.join(team.repo, tree, "@-", rec["bookmark"],
                                lock=lambda _path: nullcontext(),
                                with_=tuple(ports.wuji_partner(word) for word in partners),
                                **ports.join_base(rec.get("base")))
    return answer, rows if answer.status == "joined" else []
