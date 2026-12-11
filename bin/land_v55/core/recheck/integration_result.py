# integration_result: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def integration_result(row: dict, results: list[dict], when: str) -> dict:
    """One recheck's record; a failed step (step_failed) keeps its last lines, its log and its failing tests. A step
    keeps its batch, "compile" or "integration", as "group" when the result has one (D486). A batched recheck's row
    carries "batch", its rows' work orders, and the record keeps it (D553)."""
    return {"time": when, "M": row["M"], "wo": row["wo"], "overlapping": row["overlapping"], "zones": row["zones"],
            **({"batch": row["batch"]} if "batch" in row else {}),
            "tests": [{"name": result["name"], "result": result["outcome"].lower(),
                       "seconds": round(result["seconds"], 1)} | queue_fields(result)
                      | ({"group": result["group"]} if "group" in result else {})
                      | ({key: result[key] for key in ("failing", "log", "tail") if result.get(key)}
                         if step_failed(result["outcome"]) else {}) for result in results]}
