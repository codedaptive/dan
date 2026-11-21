# stated_stamp_docs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stated_stamp_docs(team: Team, row: dict, rec: dict, prev: str) -> dict | None:
    per, general = stated_levels(team, prev, rec.get("tip"), rec)
    if not per and not general:
        return None
    docs = dict(per)
    if general:
        for file in out(team.repo, "diff", "--name-only", prev, row["hash"]).splitlines():
            if file.endswith(".md") and not file.startswith("docs/_public/") and file not in docs \
                    and _version(git(team.repo, "show", f"{row['hash']}:{file}", check=False).stdout):
                docs[file] = general
    return docs
