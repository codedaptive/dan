# judged_docs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def judged_docs(team: Team, prev: str, landed: str, files: list[str], pair_docs: list[str], per: dict,
                general: str | None, api: dict) -> tuple[dict, list[str]]:
    """v5.1 §7's judgement of one landing prev..landed: ({governed document: level}, the zone's SPEC and INTERFACE
    pair when it moves together, else []). files are the paths the landing changed, pair_docs the zone's SPEC and
    INTERFACE (zone_docs), per and general the stated levels (stated_levels), api the landing's api record ({} when
    it has none). A governed document is a Markdown file outside docs/_public/ versioned at prev and at landed; it
    takes its stated level, else "hand" when its version changed, else "patch". A level stated for a document the
    landing did not change applies when the document is versioned. A removed or changed declaration makes the pair
    MAJOR, an added one MINOR, unless one of them was set by hand. The pair carries one version: both move, at the
    higher level, or neither."""
    def ver(ref, f):
        return _version(git(team.repo, "show", f"{ref}:{f}", check=False).stdout)
    level_api = "major" if api.get("removed") or api.get("changed") else "minor" if api.get("added") else None
    docs = {}
    for f in files:
        if not f.endswith(".md") or f.startswith("docs/_public/"):
            continue
        old, new = ver(prev, f), ver(landed, f)
        if old and new:                 # governed, and not new with this landing
            docs[f] = per.get(f) or general or ("hand" if old != new else "patch")
    for f, level in per.items():        # a level stated for a document the landing did not change
        if f not in docs and ver(landed, f):
            docs[f] = level
    pair = [f for f in pair_docs if ver(landed, f)]
    if level_api and not any(docs.get(f) == "hand" for f in pair):
        for f in pair:
            if f not in per and not (general and f in docs):
                docs[f] = max(docs.get(f, "patch"), level_api, key=LEVELS.index)
    if any(f in docs for f in pair):    # a zone's SPEC and INTERFACE carry one version: both move, or neither
        lv = [docs[f] for f in pair if docs.get(f) not in (None, "hand")]
        for f in pair:
            docs[f] = max(lv, key=LEVELS.index) if lv else "hand"
    return docs, pair if len(pair) > 1 and any(f in docs for f in pair) else []
