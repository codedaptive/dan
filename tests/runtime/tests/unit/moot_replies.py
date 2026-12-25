import json

def timeline(*facts, completeness="incomplete"):
    return json.dumps({"result": {"structuredContent": {
        "meta": {"completeness": completeness, "effect": "read"},
        "data": {"facts": list(facts)}, "surface_version": "v2", "tool": "moot_fact_timeline",
    }}}).encode()


def search(*facts):
    return json.dumps({"result": {"structuredContent": {
        "meta": {"completeness": "incomplete", "effect": "read"},
        "data": {"facts": list(facts)}, "surface_version": "v2", "tool": "moot_fact_search",
    }}}).encode()


BOTH = b'{"result":{"structuredContent":{"data":{"facts":[{"fact_id":"1","subject":"lanes","predicate":"decided","object":"old","state":"active"},{"fact_id":"2","subject":"lanes","predicate":"decided","object":"cut","state":"active"}]}}}}'
SEARCH = ("moot_fact_search", {"subject": "lanes", "limit": 100})
RETIRE = ("moot_retire_fact", {"fact_id": "1", "reason": "superseded"})


EMPTY = b'{"result":{"structuredContent":{"data":{"facts":[]}}}}'
OK = b'{"result":{"structuredContent":{"data":{}}}}'
FULL_PAGE = json.dumps({"result": {"structuredContent": {"data": {"facts": [
    {"fact_id": str(day), "subject": "lanes", "predicate": "decided", "object": f"day {day}", "state": "active",
     "event_time": f"2026-{1 + day // 28:02d}-{1 + day % 28:02d}T00:00:00Z"}
    for day in range(100)
]}}}}).encode()
