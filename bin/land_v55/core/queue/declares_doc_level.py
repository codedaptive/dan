# declares_doc_level: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def declares_doc_level(team: Team, rec: dict) -> bool:
    """Its own commits (or a land --doc-level --doc already recorded) state a level for a named document that exists on integration (a
    fix-forward for a missing Doc-Level line: moot #3882). Such a work order changes no file and lands as docs only;
    docs_pass records the level for the next stamp."""
    text = out(rec["tree"], "log", "--no-merges", "--format=%B", f"{team.integration}..HEAD")
    named = [m.group(1) for m in DOC_LEVEL.finditer(text) if m.group(1)]
    named += [x["doc"] for x in rec.get("doc_level", []) if x.get("doc")]
    return any(git(team.repo, "cat-file", "-e", f"{team.integration}:{path}", check=False).returncode == 0
               for path in named)
