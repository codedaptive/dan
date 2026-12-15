import json
import shlex
from pathlib import Path

from dan.landing.docs_pass.changelogs import (
    write_stamp_changelogs,
    write_stamp_documents,
)
from dan.landing.docs_pass.pending import (
    collect_stamps,
    owe_stamps,
    published_stamps,
    unpromoted_stamp,
)
from dan.landing.docs_pass.targets import (
    StampFailed,
    align_doc_targets,
    document_targets,
    run_after,
    stamp_levels,
    stamp_step_output,
)
from dan.landing.documents.names import stamp_name
from dan.landing.queue.commands import cmd_wo_retire
from dan.landing.queue.entries import entry_path
from dan.landing.recheck.commands import argparse_ns
from dan.landing.shared.commands import MADE_BY, git, now, out, spawn
from dan.landing.validation.target import ancestry
from dan.landing.wo_trees.cut import wo_cut_git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def stamp_docs(ports: LandingPorts, team: Team, h: str, base: str) -> str | None:
    """Submit one durable stamp from proven integration, without waiting for checks, review or landing. This is the
    v5.4 promotion path; v5.5 stamps in the landing (stamp_in_landing)."""
    if not (team.cfg.get("docs") or {}).get("enabled"):
        return None
    known = stamp_name(ports, team, h)
    pf = team.dir / "docs-pending.jsonl"
    pend = (
        [json.loads(line) for line in ports.files.read_text(pf).splitlines() if line.strip()]
        if ports.files.exists(pf)
        else []
    )
    if known and resume_stamp(ports, team, known):
        owed = [row for row in pend if ancestry(ports, team)(row["hash"], h)]
        if owed:
            tip = team.wo(known)["branch"] if ports.files.exists(team.wo_file(known)) else f"refs/landed/{known}"
            settle_stamp(ports, team, pend, owed, out(ports, team.repo, "rev-parse", tip))
        return known
    earlier = unpromoted_stamp(ports, team, h, known or "")
    if earlier:
        ports.emit(
            f"Document stamp waits: {earlier} is not on base yet; what this promotion owes is stamped by the first "
            f"promotion that holds it.",
            file=ports.stderr(),
        )
        return None
    base_hash = out(ports, team.repo, "rev-parse", base)
    take = collect_stamps(ports, team, h, base_hash, pend)
    if not take:
        return None
    wo = stamp_name(ports, team, h, new=True)
    owe_stamps(ports, team, pend, take)
    tip = commit_stamp(ports, team, wo, h, take, base_hash)
    settle_stamp(ports, team, pend, take, tip)
    if tip is None:
        return None
    spawn(ports, shlex.join([ports.python, str(ports.here / "codeteam-land"), str(team.manifest), "land", wo]))
    return wo


def resume_stamp(ports: LandingPorts, team: Team, wo: str) -> bool:
    if ports.files.exists(team.wo_file(wo).with_suffix(".landed.json")):
        return True
    if not ports.files.exists(team.wo_file(wo)):
        return False
    if entry_path(team, wo, ports=ports):
        return True
    rec = team.wo(wo)
    messages = out(ports, team.repo, "log", "--format=%B", rec["branch"], "--not", team.integration)
    if MADE_BY in messages.splitlines():
        spawn(ports, shlex.join([ports.python, str(ports.here / "codeteam-land"), str(team.manifest), "land", wo]))
        return True
    cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="stamp cut without a stamp commit"), ports=ports)
    return False


def settle_stamp(ports: LandingPorts, team: Team, pend: list[dict], take: list[dict], tip: str | None) -> None:
    ports.files.write_text(
        team.dir / "docs-pending.jsonl", "".join((json.dumps(row) + "\n" for row in pend if row not in take))
    )
    stamped = ({"wo": row["wo"], "hash": row["hash"], "stamp": tip, "time": now(ports)} for row in take)
    ports.files.append(team.dir / "docs-stamped.jsonl", "".join(json.dumps(row) + "\n" for row in stamped))


def commit_stamp(ports: LandingPorts, team: Team, wo: str, h: str, take: list[dict], base_hash: str) -> str | None:
    """The stamp commit in a work order of its own. A failure retires that work order (the next promotion cuts a
    fresh one; the rows stay owed) and raises StampFailed with the step's own output. This is the v5.4 promotion path;
    v5.5 stamps in the landing (stamp_in_landing)."""
    wo_cut_git(ports, team, "orc", wo, staff_as_orc=True)
    try:
        return write_stamp_commit(ports, team, wo, h, take, base_hash)
    except BaseException:
        try:
            cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="stamp failed"), ports=ports)
        except BaseException:  # the stamp's own failure is the one to report
            pass
        raise


def write_stamp_commit(
    ports: LandingPorts, team: Team, wo: str, h: str, take: list[dict], base_hash: str
) -> str | None:
    rec = team.wo(wo)
    rec["made_by"] = "codeteam-land"
    team.save_wo(rec)
    tree = Path(rec["tree"])
    levels, groups = stamp_levels(take)
    targets = document_targets(ports, team, tree, levels, base_hash, published_stamps(ports, team, base_hash, h))
    align_doc_targets(ports, tree, targets, groups)
    logs = write_stamp_documents(ports, tree, take, targets)
    write_stamp_changelogs(ports, team, tree, logs)
    rec["stamp_docs"] = sorted({*targets, *logs})
    team.save_wo(rec)
    run_after(ports, team, tree, logs, lambda: git(ports, tree, "add", "-A"))
    git(ports, tree, "add", "-A")
    if not out(ports, tree, "status", "--porcelain"):
        cmd_wo_retire(team, argparse_ns(wo=wo, force=True, reason="nothing to stamp"), ports=ports)
        return None
    env = dict(
        ports.environment(),
        GIT_AUTHOR_NAME="codeteam-land",
        GIT_COMMITTER_NAME="codeteam-land",
        GIT_AUTHOR_EMAIL="codeteam@local",
        GIT_COMMITTER_EMAIL="codeteam@local",
    )
    done = git(
        ports,
        tree,
        "commit",
        "-q",
        "-m",
        f"docs: versions, dates and changelog entries for promotion "
        f"{wo.removeprefix('docs-stamp-')} ({len(take)} work order{'s' if len(take) != 1 else ''})\n\n{MADE_BY}",
        env=env,
        check=False,
    )
    if done.returncode:
        raise StampFailed(f"the stamp commit was refused (exit {done.returncode}):\n{stamp_step_output(done)}")
    return out(ports, tree, "rev-parse", "HEAD")
