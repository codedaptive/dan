# stage2_record: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage2_record(results: list[dict], group: str | None = None) -> list[dict]:
    """A step the machine stopped is recorded by what stopped it, "disk" or "cache", not "fail" (Orc-Moot #4108 and
    #4125, D402 and D406). A step that waited for the build queue carries that wait as "queued", which its
    "seconds" include (D433), and a step whose zone-tool output gives its run carries it as "ran" (R-26) and the
    build within that run as "build" (D585); its "start" and "end" place that run on the clock (D564). Each row
    carries its batch as "group" ("compile", "unit" or "integration") when one is given, so a zone's unit run and
    its integration run of the same folders read as two batches, not one step run twice (D486). A step whose output
    named test records carries their paths as "records", which the landing copies into land/ (keep_stage2_records,
    D554)."""
    return [{"step": result["name"], "result": result.get("stopped_by") or result["outcome"].lower(),
             "seconds": round(result["seconds"], 1)} | queue_fields(result)
            | ({"records": result["records"]} if result.get("records") else {})
            | ({"group": group} if group is not None else {}) for result in results]
