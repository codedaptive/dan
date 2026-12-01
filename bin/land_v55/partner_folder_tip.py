from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def partner_folder_tip(team: Team, rec: dict, partner: str, own: str, cfg: Path) -> str | None:
    """The last commit of the partner zone's open request folder in rec's landing set (SPEC v5.5 §17 step 2: the
    lead runs G1 against the partners' changes, which sit in their unjoined folders while the members compile only
    together), or None when there is none.

    The set (zone_set of rec["zone"]) names one member order per zone; the partner's counts when its record exists
    (team.wo_file, since team.wo dies on a missing one), it has a "workspace", no "joined", and its tree is a jj
    workspace of team.repo. Its committed work is read in rec["tree"] through jj's `"<workspace>"@-`, so the
    partner's folder is never snapshotted: the heads of `(<bound>)..<workspace>@-`, where bound is its
    merge_parents, its zone bookmark and every other member zone of the set (the joining zone among them), minus
    `(<own>)::`. own is a revset of the joining request's own commits; a partner commit made on a merge with them (a
    partner fix committed on its exit-3 merge) would bring them back into the joiner's own merge, so it is left out.
    None also when that revset is empty."""
    members = (host.zone_set(team, rec["zone"]) or {}).get("members", [])
    wo = next((member["wo"] for member in members if member["zone"] == partner), None)
    if wo is None or not team.wo_file(wo).exists():
        return None
    prec = host.json.loads(team.wo_file(wo).read_text())
    if "workspace" not in prec or "joined" in prec or not host.jj_workspace_of(team, prec["tree"]):
        return None
    others = (f"zone/{member['zone']}" for member in members if member["zone"] != partner)
    bound = "|".join([*prec.get("merge_parents", []), prec["bookmark"], *others])
    jj = host.codeteam_jj
    heads = jj._log(rec["tree"], f'heads((({bound})..("{prec["workspace"]}"@-)) ~ ({own})::)', jj._LIST_COMMITS,
                    cfg, None).split()
    return heads[0] if heads else None
