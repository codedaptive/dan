from __future__ import annotations

from collections.abc import Mapping, Sequence


def close_facts(results, tested_id: str | None, *, revision: str, ref: str, sha: str, join_receipt: Mapping | None,
                push_readback: Mapping | None,
                prior_join_receipts: Sequence[Mapping]) -> tuple[dict, list[str], list[str]]:
    """The saved receipts plan_close_reports takes, each lifecycle fact from its own, then what a present push readback
    lacks and where it disagrees with the verified revision, ref and SHA. A time or actor no receipt holds is left
    out."""
    tested = next((result for result in results if result.id == tested_id), None)
    zone_test = {"revision": revision, **({"at": tested.at, "actor": tested.actor} if tested else {})}
    pushed = {"pushed": revision, "remote": sha, "ref": ref} if sha else None
    missing, conflicts = [], []
    if pushed and push_readback is not None:
        for name, value in (("revision", revision), ("ref", ref), ("sha", sha)):
            if not (saved := push_readback.get(name)):
                missing.append(f"push readback {name}")
            elif value and saved != value:
                conflicts.append(f"push readback {name}: saved {saved}, verified {value}")
        pushed |= {"at": push_readback.get("at"), "actor": push_readback.get("actor")}
    facts = {"join": join_receipt, "zone-test-pass": zone_test, "push-verified": pushed}
    return {"facts": facts, "prior_join_receipts": prior_join_receipts}, missing, conflicts
