from argparse import Namespace
from collections.abc import Callable

from dan.landing.findings.counts import finding_counts
from dan.landing.findings.listing import filtered_findings
from dan.landing.findings.store import append_findings
from dan.landing.review.findings import all_findings, load_findings
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


class LocalFindings:
    def __init__(self, ports: LandingPorts) -> None:
        self._ports = ports

    def file(self, team: Team, key: str, build: Callable[[list[dict]], list[dict]]) -> list[dict]:
        return append_findings(self._ports, team, key, build)

    def get(
        self, team: Team, key: str | None = None, *, open_only: bool = False, zone: str | None = None
    ) -> list[dict]:
        items = (list(all_findings(team, ports=self._ports)) if key is None
                 else load_findings(team, key, ports=self._ports))
        return filtered_findings(items, Namespace(open=open_only, zone=zone))

    def tally(
        self, findings: list[dict], sent_back: list[dict], receipts: bool = False, *,
        g2: list[dict] | tuple[dict, ...] = ()
    ) -> dict:
        return finding_counts(findings, sent_back, receipts, g2=g2)
