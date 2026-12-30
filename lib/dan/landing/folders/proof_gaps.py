from __future__ import annotations


def proof_gaps(results, pair: tuple, revision: str, readback: dict) -> tuple[list[str], list[str]]:
    """What the saved readback and the pair's stored results lack, and where they disagree."""
    tested_id, push_id = pair
    found = {result.id for result in results}
    missing = [f"saved {name}" for name, value in readback.items() if not value]
    missing += [f"stored {name} result {item}" for name, item in zip(("zone-test", "push-verified"), pair)
                if item and item not in found]
    if any(result.id == tested_id and not (result.evidence and all(result.evidence)) for result in results):
        missing.append("zone-test receipt")
    sha, conflicts = readback["sha"], []
    if sha and revision and sha != revision:
        conflicts.append(f"sha: saved {sha}, revision {revision}")
    for push in [result for result in results if result.id == push_id][:1]:
        recorded = dict(item.split("=", 1) for item in push.evidence if "=" in item)
        for name, value in readback.items():
            if not recorded.get(name):
                missing.append(f"stored {name}")
            elif value and recorded[name] != value:
                conflicts.append(f"{name}: saved {value}, stored {recorded[name]}")
    return missing, conflicts
