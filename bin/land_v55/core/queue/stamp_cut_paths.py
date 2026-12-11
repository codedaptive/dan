# stamp_cut_paths: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_cut_paths(team: Team, rec: dict) -> set[str]:
    """The document paths a docs-stamp cut recorded as its own (rec's stamp_docs), when the cut carries the tool's
    three marks (SPEC v5.5 §8 step 6): a docs-stamp- name, made_by codeteam-land, and the Made-By trailer on each of
    its own commits, at least one (tool_made_reason). Otherwise none."""
    if not rec.get("wo", "").startswith("docs-stamp-") or rec.get("made_by") != "codeteam-land":
        return set()
    commits = own_commits(team, out(rec["tree"], "rev-parse", "HEAD"), [], [])
    messages = [out(rec["tree"], "show", "-s", "--format=%B", c) for c in commits]
    if not commits or not tool_made_reason(rec, messages):
        return set()
    return set(rec.get("stamp_docs") or ())
