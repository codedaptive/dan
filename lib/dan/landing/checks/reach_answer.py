import json
from argparse import Namespace

from dan.landing.checks.plan import g7_test_commands
from dan.landing.folders.guards import require_v55
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.landing.membership import landing_members
from dan.landing.landing.workspace import Lock
from dan.landing.shared.commands import die
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_reach_answer(ports: LandingPorts, team: Team, a: Namespace) -> None:
    require_v55(ports, "reach-answer", team)
    path = team.dir / LANDING_FILE
    with Lock(ports, team):
        if not is_file(path, ports=ports):
            die(ports, "reach-answer: no landing waits for a verdict")
        rec = json.loads(ports.files.read_text(path))
        if a.batch not in {member["change_id"] for member in landing_members(rec)}:
            die(ports, f"reach-answer: {a.batch} is not in the waiting landing")
        if not rec.get("unplaced"):
            die(ports, "reach-answer: no unplaced changes")
        if a.kits == ["none"]:
            if not a.reason or not a.reason.strip():
                die(ports, "reach-answer: none requires --reason")
            rec["reach_answer"] = {"none": a.reason}
            rec.pop("g7_second", None)
        else:
            for kit in a.kits:
                if kit not in team.zones:
                    die(ports, f"reach-answer: unknown kit {kit}")
            second = g7_test_commands(ports, team, team.root / INTEGRATION_FOLDER, a.kits, [])
            if not second:
                die(ports, f"reach-answer: {' '.join(a.kits)} has no G7 step to run; answer none --reason")
            rec["reach_answer"] = {"kits": a.kits}
            rec["g7_second"] = second
        rec.pop("g7_second_passed", None)
        save_record(ports, path, rec)
