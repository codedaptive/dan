def promotion_cases(fixture: dict) -> list[dict]:
    return [
        {
            "name": f"{fixture['name']}[{i}]",
            "transition": step["transition"],
            "parent": step["parent"],
            "revision": step["revision"],
            "scope": step["scope"],
            "revisions": step.get("revision_of", {}),
            "policy": step["policy"] if "policy" in step else fixture["policy"],
            "results": [*fixture["results"], *step.get("results", [])],
            "expected": fixture["expected"][i],
        }
        for i, step in enumerate(fixture["request"])
        if step["operation"] == "evaluate" and "order" not in step
    ]
