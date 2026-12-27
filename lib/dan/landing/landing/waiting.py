from __future__ import annotations

from pathlib import Path

import dan.landing.checks.owners as checks_owners
import dan.landing.landing.documentation as landing_documentation
import dan.landing.landing.membership as landing_membership
import dan.landing.publication.batch as publication_batch
import dan.landing.publication.single as publication_single
from dan.landing.comment_only.labels import no_build_label
from dan.landing.docs_pass.publication import stamp_in_landing
from dan.landing.folders.guards import jj_failures
from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.shared.commands import out
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def wait_for_verdict(ports: LandingPorts, team: Team, change: str | None, rec: dict, folder: Path, step: str) -> None:
    """First the docs stamp is committed onto integration (stamp_in_landing, SPEC v5.5 §8 step 4), before a
    comment-only squash is published or G7 judges the tip, so G7 tests it with the landing; a failed stamp is logged
    and the landing goes on. The landed record's last G6 step (SPEC v5.5 §8 step 5): a comment-only squash
    (comment_only_squash), when the whole diff from rec["base"] to integration's tip is comment-only too, is labelled
    no_build, saved in LANDING_FILE and published at once without G7 (publish_landing, or publish_batch for a batch,
    under `step`, with comments_only); otherwise the G7 commands are printed and kept under "g7" (g7_steps) and the
    record waits in LANDING_FILE for land-verdict. In a batch with a member that is not comment-only, each
    comment-only member is labelled no_build before g7_steps, which leaves the files only such members changed out of
    G7; a batch is published at once only when every member is comment-only. A waiting batch prints one line naming
    its members. A publish here reports a library failure as `<step> <change>: <error>` (`<step>: <error>` for a
    batch), exit 1 (jj_failures). A single landing sent back, withdrawn or reworked after it landed
    (unapproved_members) is refused, exit 3; a batch member so found leaves and the rest land
    again (reland_rest) and wait for a full G7, exit 3 only when nothing is left to publish."""
    stamp_in_landing(ports, team, rec, folder)
    waiting = team.dir / LANDING_FILE
    label = no_build_label("comment-only")
    members = landing_membership.landing_members(rec)
    cheap = [member for member in members if landing_documentation.comment_only_squash(ports, team, member["commit"])]
    if len(cheap) == len(members) and _whole_diff_comment_only(ports, team, rec):
        for member in members:
            member["no_build"] = label
        rec["no_build"] = label
        save_record(ports, waiting, rec)
        ports.emit(label)
        with jj_failures(ports, step if change is None else f"{step} {change}"):
            if "batch" in rec:
                publication_batch.publish_batch(ports, team, rec, folder, step, comments_only=True)
            else:
                publication_single.publish_landing(ports, team, change, rec, folder, step, comments_only=True)
        return
    if len(cheap) < len(members):
        for member in cheap:
            member["no_build"] = label
    if jin2(team.m):
        ports.emit(f"combined integration tests: run ccjin prove --level rit in {folder} with combined-tests-run")
    else:
        checks_owners.g7_steps(ports, team, folder, rec)
    save_record(ports, waiting, rec)
    if "batch" in rec:
        ports.emit(f"batch: {len(members)} squashes wait for one verdict: {' '.join(m['change_id'] for m in members)}")


def _whole_diff_comment_only(ports: LandingPorts, team: Team, rec: dict) -> bool:
    # The comments-only evidence is for the commit `ccwuji publish` pushes, integration's tip, so §8 step 5's check
    # runs on the whole diff from the base to it (SPEC v5.5, The evidence it records).
    return landing_documentation.comment_only_squash(
        ports, team, out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}"), rec["base"]
    )
