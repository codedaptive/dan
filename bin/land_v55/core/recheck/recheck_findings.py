# recheck_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_findings(tests: list[dict], open_fixes: list[dict]) -> dict:
    changes = {"open": [], "add": [], "close": []}
    for test in tests:
        if test["result"] == "skipped":  # proves nothing: no finding opens, grows or closes
            continue
        fixes = [fix["id"] for fix in open_fixes if fix["test"] == test["name"]]
        if test["result"] == "pass":
            changes["close"].extend(fixes)
        elif fixes:
            changes["add"].extend(fixes)
        else:
            changes["open"].append(test["name"])
    return {key: list(dict.fromkeys(values)) for key, values in changes.items()}
