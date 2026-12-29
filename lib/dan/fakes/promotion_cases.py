from dan.model.policy_result import PolicyResult


def promotion_cases(fixture: dict) -> list[dict]:
    recorded: dict[tuple[str, bool], list[dict]] = {}
    cases = []
    for i, step in enumerate(fixture["request"]):
        if step["operation"] == "result":
            stored = recorded.setdefault((step["id"], step.get("missing_store", False)), [])
            result = PolicyResult(step["result_id"], step["name"], step["outcome"], step["revision"], step["scope"],
                                  step["at"], step["actor"], tuple(step["evidence"]),
                                  step.get("supersedes")).to_json()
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
