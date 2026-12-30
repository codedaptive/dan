from collections.abc import Sequence

from dan.model.stored_results import StoredResults


def close_refusal(evidence: Sequence[str], stored: StoredResults) -> str | None:
    if stored.state not in ("results", "empty"):
        return "close-order-unreadable"
    resolved = {result.id: result for result in stored.results}
    if any(result_id not in resolved for result_id in evidence):
        return "close-evidence-unresolved"
    named = [resolved[result_id] for result_id in evidence]
    if sorted(result.name for result in named) != ["push-verified", "zone-test"]:
        return "close-evidence-kind"
    if any(result.outcome != "pass" for result in named):
        return "close-evidence-failed"
    if any(result.supersedes in evidence for result in stored.results):
        return "close-evidence-superseded"
    if named[0].revision != named[1].revision:
        return "close-evidence-revision"
    return None
