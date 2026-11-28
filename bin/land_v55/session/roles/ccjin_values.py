from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def ccjin_values(lane_path, ccjin) -> dict[str, str]:
    """zone-v55.md's G1-G3 fragments for a folder lane of a ccjin team (SPEC-tatertot-stage5 §2), over the
    non-ccjin text common_values gives the same keys. The lead runs the unit checks itself, the reviewer reads
    their records, and a join moved by exit 3 asks ccjin what is left to prove. No value holds a `{{`: render
    replaces keys one at a time, so a nested placeholder renders only if its key comes later."""
    run = f"`{ccjin} run --level unit {lane_path}`"
    read = f"`{ccjin} status` and `{ccjin} show`"
    return {
        "ccjin_tests": f" The one exception is a request's unit checks: its lead runs them as {run}.",
        "g1_tests": f"the lead runs {run} itself and reads its short report (no test runner is started)",
        "g2_review": f"reads {read} and runs nothing",
        "lead_review": f"\n- Change review in G2: the reviewer reads {read}; nothing runs.",
        "join_rerun": (f"`{ccjin} status --level unit {lane_path}` names what the move left unproven; "
                       f"run G1 again as {run}"),
        "lead_ccjin": f", `{ccjin} run`, `{ccjin} status`, `{ccjin} show`",
    }
