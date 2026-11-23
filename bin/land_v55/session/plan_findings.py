from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it

import posixpath

FIX = ("fix: rerun `codeteam preflight-lookup <every file the request changes> -p {tree}` on the full file set, "
       "then plan-check again")
# tn's receipts folder (SPEC-tatertot-stage5 §5): by rule only tn writes under it, and it is writable inside every
# zone's walls, so a request's receipts there are not files its plan names.
RECEIPTS = "validation/tensile/"


def plan_findings(changed: list[str], plan: set[str] | None, tree: str, root_files: list[str]) -> list[dict]:
    """plan-check's findings for a request folder at tree, each {"kind", "where", "what"}: one "missing-plan" row when
    no plan is recorded (plan None), else one "unplanned-file" row per changed file the plan does not name, in the
    order changed lists them, each file once. Both sides are normalised (an absolute path under tree made relative,
    then posixpath.normpath) and matched exactly: a planned directory does not cover the files in it. When root_files
    (the team's [land] root_files) holds "tensile.toml", a changed file under validation/tensile/ gets no row."""
    fix = FIX.format(tree=tree)
    if plan is None:
        return [{"kind": "missing-plan", "where": tree,
                 "what": f"Reason: missing-plan no preflight-lookup plan is recorded for {tree}; {fix}"}]
    planned = {_normal(path, tree) for path in plan}
    tensile = "tensile.toml" in root_files
    rows, seen = [], set()
    for path in changed:
        where = _normal(path, tree)
        if where in planned or where in seen or (tensile and where.startswith(RECEIPTS)):
            continue
        seen.add(where)
        rows.append({"kind": "unplanned-file", "where": where,
                     "what": f"Reason: unplanned-file {where} changed but is not in the preflight-lookup plan for "
                             f"{tree}; {fix}"})
    return rows


def _normal(path: str, tree: str) -> str:
    """path relative to tree when it is an absolute path under tree, then normalised."""
    path = posixpath.normpath(path)
    root = posixpath.normpath(tree)
    if posixpath.isabs(path) and path.startswith(root.rstrip("/") + "/"):
        path = posixpath.relpath(path, root)
    return posixpath.normpath(path)
