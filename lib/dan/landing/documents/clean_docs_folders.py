from __future__ import annotations

from functools import partial

from dan.landing.folders.changes import uncommitted
from dan.landing.folders.keep_request_work import keep_request_work
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.kept_on_failure import kept_on_failure
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.retirement import retire_request
from dan.landing.review.records import read_landing_rows
from dan.landing.review.zit_verdict import zit_verdict
from dan.manifest.reader import runs_ccjin
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def clean_docs_folders(ports: LandingPorts, team: Team, by: str) -> None:
    """Remove each landed docs request's folder once its zone's tested commit holds the work and reads back."""
    for entry in ports.docs_queue().docs_folders(team.root):
        wo = entry["wo"]
        if not ports.files.exists(team.wo_file(wo)):
            continue
        with kept_on_failure(ports, partial(kept_line, wo)):
            rec = team.wo(wo)
            tested = _tested_commit(ports, team, rec["zone"], entry["commit"])
            push_to_remote(ports, team, rec["zone"], tested, to_zone=True)
            _remove(ports, team, rec, by)


def _tested_commit(ports: LandingPorts, team: Team, zone: str, commit: str) -> str:
    """The commit of the zone's newest passing ZIT run that holds commit; raises when there is none."""
    for row in reversed(read_landing_rows(team, ports=ports)):
        if (zit_verdict(row, zone) is True
                and ports.git_history.is_ancestor(str(team.repo), commit, row["commit"])):
            return row["commit"]
    raise JjError(f"zone/{zone} has no passing ZIT run holding {commit} yet")


def _remove(ports: LandingPorts, team: Team, rec: dict, by: str) -> None:
    if uncommitted(ports, rec, except_records=not runs_ccjin(team)):
        raise JjError("it has uncommitted changes")
    remove_request_tree(ports, team, rec, force=True, checkpoint=keep_request_work(ports, team, rec, joined=False))
    retire_request(ports, team, rec, by)
