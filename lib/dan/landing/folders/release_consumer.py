from __future__ import annotations

from pathlib import Path

from dan.landing.checks.command import tool_check
from dan.landing.checks.proof import gate, request_gate, result_ids
from dan.landing.checks.record import append_tool_check, own_diff_hash
from dan.landing.features.revision_key import revision_key
from dan.landing.features.store import FeatureStore
from dan.landing.folders.join_state import JoinState
from dan.landing.folders.ting_index import forget_folder, index_folder
from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import GATE, die, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def release_consumer(ports: LandingPorts, team: Team, rec: dict, row: dict, revisions: dict[str, str]) -> JoinState:
    history, folder, wo = ports.git_history, rec["tree"], rec["wo"]
    zone = history.resolve(folder, rec["bookmark"])
    tip = history.resolve(folder)
    if history.resolve(folder, f"{tip}^{{tree}}") != row["tree"]:
        die(ports, f"join {wo}: request changed while taking the locks; join again", GATE)
    composition = _compose(ports, rec, zone, revisions)
    merged = _replay(ports, rec, tip, composition)
    _prove(ports, team, rec, zone, merged, row, revision_key(revisions))
    if history.resolve(folder) != tip or FeatureStore(ports, team).sides(wo) != revisions:
        die(ports, f"join {wo}: request or producers changed during proof; join again", GATE)
    _release(ports, team, rec)
    tree, conflicts = history.merge_preview(folder, "HEAD", composition)
    if conflicts or tree != history.resolve(folder, f"{merged}^{{tree}}"):
        die(ports, f"join {wo}: release changed the proven inputs; run tool-check and join again", GATE)
    return JoinState(wo, rec["bookmark"], [], zone, False)


def _release(ports: LandingPorts, team: Team, rec: dict) -> None:
    folder, wo = rec["tree"], rec["wo"]
    try:
        ports.history.release_folder(folder)
    except JjError as error:
        if (error.answer or {}).get("exit") != GATE:
            raise
        die(ports, f"join {wo}: release conflicts; kept the request on its producers: {error}", GATE)
    base = ports.wuji_base(folder, settled=True)
    if not base:
        die(ports, f"join {wo}: cannot establish the released request's base", GATE)
    rec["base"] = rec["zone_boundary"] = base
    rec.pop("merge_parents", None)
    team.save_wo(rec)


def _replay(ports: LandingPorts, rec: dict, tip: str, composition: str) -> str:
    history, folder = ports.git_history, rec["tree"]
    base = ports.wuji_base(folder, settled=True)
    if not base or not history.is_ancestor(folder, base, tip):
        die(ports, f"join {rec['wo']}: cannot establish the request's base", GATE)
    onto = history.commit_tree(folder, history.resolve(folder, f"{composition}^{{tree}}"), (base,),
                               f"Updated inputs for {rec['wo']}")
    tree, conflicts = history.merge_preview(folder, onto, tip)
    if tree is None:
        die(ports, f"join {rec['wo']}: replay conflicts in {', '.join(conflicts)}", GATE)
    return history.commit_tree(folder, tree, (composition,), f"Proof of {rec['wo']}")


def _compose(ports: LandingPorts, rec: dict, tip: str, revisions: dict[str, str]) -> str:
    history, folder = ports.git_history, rec["tree"]
    for name, side in revisions.items():
        tree, conflicts = history.merge_preview(folder, tip, side)
        if tree is None:
            die(ports, f"join {rec['wo']}: producer {name} conflicts in {', '.join(conflicts)}", GATE)
        tip = history.commit_tree(folder, tree, (tip, side), f"Proof of {rec['wo']} with {name}")
    return tip


def _prove(ports: LandingPorts, team: Team, rec: dict, zone: str, merged: str, row: dict, revision: str) -> None:
    history, folder = ports.git_history, rec["tree"]
    tree = history.resolve(folder, f"{merged}^{{tree}}")
    changed = history.changed_paths(folder, row["tree"], tree)
    needs_check = touches_zone(team.zones, changed, rec["zone"])
    own_diff = row["own_diff"]
    if not changed and jin2(team.m) and history.is_ancestor(folder, zone, "HEAD"):
        request_gate(ports, team, rec, zone)
    elif needs_check or jin2(team.m):
        own_diff = _prove_tree(ports, team, rec, zone, merged, needs_check)
    if tree != row["tree"] or row.get("revision") != revision:
        append_tool_check(ports, team, rec["wo"], {
            "tree": tree, "commit": merged, "revision": revision, "own_diff": own_diff, "exit": 0,
            "time": now(ports), **({} if needs_check else {"carried_from": row["tree"]})})


def _prove_tree(ports: LandingPorts, team: Team, rec: dict, zone: str, merged: str, needs_check: bool) -> str:
    scratch = Path(ports.files.temporary_folder(prefix="dan-consumer-"))
    tree, repo = scratch / "tree", str(team.repo)
    try:
        ports.git_history.add_worktree(repo, str(tree), merged, detached=True)
        try:
            index_folder(ports, tree)
            if needs_check and tool_check(ports, team, tree, rec["wo"], []):
                die(ports, f"join {rec['wo']}: tool-check did not pass on its producers", GATE)
            if jin2(team.m):
                answer = gate(ports, team, tree, level="zut", base=zone)
                rec["result_ids"] = result_ids(answer)
                if answer["exit"]:
                    team.save_wo(rec)
                    die(ports, f"join {rec['wo']}: Jin did not prove the request", GATE if answer["exit"] == 3 else 1)
            return own_diff_hash(ports, team, tree, zone, rec.get("paths"))
        finally:
            forget_folder(ports, tree)
            ports.git_history.remove_worktree(repo, str(tree), force=1)
    finally:
        ports.files.discard_folder(scratch)
