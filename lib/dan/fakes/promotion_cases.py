from dan.model.policy_result import PolicyResult

_LIFECYCLE = ("cut", "feature", "add-dependency", "close", "cleanup-pending", "cleanup-resolved")


def _lifecycle_case(name: str, step: dict, expected: dict) -> dict:
    call = dict(step)
    removal = call.pop("removal", None)
    if removal == "removed":
        call["removed"] = True
    elif removal is not None:
        call["kept"] = [removal]
    if "state" in expected:
        expected = {**expected, "record": {"id": step["id"], "state": expected["state"]}}
    return {"name": name, "call": call, "expected": expected}


def promotion_cases(fixture: dict, *, lifecycle: bool = False) -> list[dict]:
    if lifecycle:
        return [
            _lifecycle_case(f"{fixture['name']}[{i}]", step, fixture["expected"][i])
            for i, step in enumerate(fixture["request"])
            if step["operation"] in _LIFECYCLE
        ]
    recorded: dict[tuple[str, bool], list[dict]] = {}
    cases = []
    for i, step in enumerate(fixture["request"]):
        if step["operation"] == "result":
            stored = recorded.setdefault((step["id"], step.get("missing_store", False)), [])
            result = {**PolicyResult(step["result_id"], step["name"], step["outcome"], step["revision"],
                                     step["scope"], step["at"], step["actor"], tuple(step["evidence"]),
                                     step.get("supersedes")).to_json(),
                      "revisions": step.get("revision_of", {})}
            cases.append({"operation": "result", "order": step["id"], "result": result,
                          "stored": list(stored), "expected": fixture["expected"][i]})
            if "rule" not in fixture["expected"][i]:
                stored.append(result)
        elif step["operation"] == "evaluate":
            cases.append({
                "operation": "evaluate",
                "name": f"{fixture['name']}[{i}]",
                "transition": step["transition"],
                "parent": step["parent"],
                "revision": step["revision"],
                "scope": step["scope"],
                "revisions": step.get("revision_of", {}),
                "policy": step["policy"] if "policy" in step else fixture["policy"],
                "results": [*fixture["results"], *step.get("results", [])],
                "order": step.get("order"),
                "stored": list(recorded.get((step.get("order"), False), [])),
                "expected": fixture["expected"][i],
            })
    return cases
