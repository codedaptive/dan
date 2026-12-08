# published_doc_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def published_doc_rows(team: Team, rows: list[dict], target: str) -> list[dict]:
    """The rows, shaped as docs-pending rows ({time, wo, zone, hash, docs, together, entry}), of the published rows
    whose squash owes governed documents, in rows' order. A row's squash merge (under ccwuji the squash commit) is its
    `landed`; a row written before `landed` was recorded is found by the subject its land gave the merge
    (land_under_zit_lock) on target's first-parent history (so under ccwuji, which makes no merge, it is never found),
    and one not found owes nothing (one stderr line). The levels are the squash's Doc-Level lines
    (stated_levels over landed^1..landed), else v5.1 §7's judgement (judged_docs). The published row holds no api
    record, so the api level comes from the squash's own range (api_range_delta); a delta that cannot be read is
    empty with an "error" key and never stops the stamp. The entry is the squash's subject: landed^2's under jj, and
    under history "ccwuji", where a land puts the squash commit itself on integration (no merge), landed's own."""
    ccwuji = codeteam_jj.history() == "ccwuji"     # read once: history() parses the manifest on each call
    merges, pairs, owed = None, {}, []
    for row in rows:
        landed = row.get("landed")
        if not landed:
            merges = _land_merges(team, target) if merges is None else merges
            landed = merges.get(f"land {row['change_id']} (zone/{row['zone']})")
        if not landed:
            print(f"docs stamp: no land merge of {row['change_id']} on {target[:10]}; it owes no documents",
                  file=sys.stderr)
            continue
        prev = out(team.repo, "rev-parse", f"{landed}^1")
        files = [f for f in out(team.repo, "diff", "--name-only", prev, landed).splitlines() if f]
        if row["zone"] not in pairs:
            pairs[row["zone"]] = zone_docs(team, team.repo, row["zone"])
        per, general = stated_levels(team, prev, landed)
        try:
            api = api_range_delta(team, row["zone"], prev, landed)
        except Exception as e:          # informational, as queue_notices treats api_delta: never stops the stamp
            api = {"removed": [], "changed": [], "added": [], "error": f"{type(e).__name__}: {e}"}
        docs, together = judged_docs(team, prev, landed, files, pairs[row["zone"]], per, general, api)
        if docs:
            owed.append({"time": row["time"], "wo": row["change_id"], "zone": row["zone"], "hash": landed, "docs": docs,
                         "together": together, "entry": out(team.repo, "log", "-1", "--format=%s",
                                                            landed if ccwuji else f"{landed}^2")})
    return owed


def _land_merges(team: Team, target: str) -> dict:
    """{subject: commit} of the merges on target's first-parent history; the newest wins a repeated subject."""
    merges = {}
    for line in out(team.repo, "log", "--first-parent", "--merges", "--format=%H %s", target).splitlines():
        commit, _, subject = line.partition(" ")
        merges.setdefault(subject, commit)
    return merges
